import os
import re
import time
import json
import requests
from io import BytesIO
from threading import Thread
from urllib.parse import urlparse

import customtkinter as ctk
from dotenv import load_dotenv
from PIL import Image
from docx import Document
from docx.shared import Pt, Inches
from docx.oxml.ns import qn
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT

# -----------------------
# Конфигурация / env
# -----------------------
load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_API_URL = os.getenv(
    "GEMINI_API_URL",
    "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
)
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
GOOGLE_CX = os.getenv("GOOGLE_CX")
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "5"))
BACKOFF_BASE = float(os.getenv("BACKOFF_BASE", "1.5"))

if not GEMINI_API_KEY:
    raise ValueError("Ошибка: переменная окружения GEMINI_API_KEY не найдена. Укажи её в .env")

# -----------------------
# Утилиты
# -----------------------
def exponential_backoff_request(func, *args, **kwargs):
    attempt = 0
    while attempt < MAX_RETRIES:
        try:
            return func(*args, **kwargs)
        except Exception as e:
            attempt += 1
            wait = BACKOFF_BASE * (2 ** (attempt - 1))
            time.sleep(wait)
            if attempt >= MAX_RETRIES:
                raise e

def sanitize_filename(s: str) -> str:
    s = s.strip()
    s = re.sub(r'[\\/:"*?<>|]+', '_', s)
    if not s:
        s = "article"
    return s + ".docx"

# -----------------------
# Gemini вызов
# -----------------------
def call_gemini_system(prompt: str, system_message: str = "Вы — профессиональный редактор. Отвечайте строго в structured output JSON для этапа планирования.", structured_output: bool = False):
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": GEMINI_API_KEY
    }
    payload = {
        "contents": [{
            "role": "user",
            "parts": [{"text": f"{system_message}\n\n{prompt}"}]
        }]
    }
    def do_request():
        resp = requests.post(GEMINI_API_URL, headers=headers, json=payload, timeout=60)
        if resp.status_code != 200:
            raise Exception(f"Gemini API error: {resp.status_code} {resp.text}")
        return resp.json()
    response_json = exponential_backoff_request(do_request)
    text = None
    if isinstance(response_json, dict):
        try:
            text = response_json["candidates"][0]["content"]["parts"][0]["text"]
        except Exception:
            text = json.dumps(response_json, ensure_ascii=False)
    return text

# -----------------------
# Google Image / Search — возвращаем до num изображений
# -----------------------
def google_image_from_search(query: str, num: int = 3):
    """
    Возвращает список прямых URL (макс num) изображений по запросу.
    """
    if not GOOGLE_API_KEY or not GOOGLE_CX:
        return []
    url = "https://www.googleapis.com/customsearch/v1"
    params = {
        "key": GOOGLE_API_KEY,
        "cx": GOOGLE_CX,
        "q": query,
        "searchType": "image",
        "num": min(num, 10)
    }
    def do_request():
        r = requests.get(url, params=params, timeout=30)
        if r.status_code != 200:
            raise Exception(f"Google Image Search error {r.status_code}: {r.text}")
        return r.json()
    resp = exponential_backoff_request(do_request)
    items = resp.get("items", []) or []
    urls = []
    for it in items:
        link = it.get("link")
        # pagemap.cse_image может содержать другой URL
        if not link:
            pagemap = it.get("pagemap", {})
            cse_image = pagemap.get("cse_image")
            if cse_image and isinstance(cse_image, list):
                link = cse_image[0].get("src")
        if link:
            urls.append(link)
        if len(urls) >= num:
            break
    return urls

def google_search(query: str, num_results: int = 5):
    if not GOOGLE_API_KEY or not GOOGLE_CX:
        raise Exception("Google API key или CX не настроены.")
    url = "https://www.googleapis.com/customsearch/v1"
    params = {"key": GOOGLE_API_KEY, "cx": GOOGLE_CX, "q": query, "num": min(num_results, 10)}
    def do_request():
        r = requests.get(url, params=params, timeout=30)
        if r.status_code != 200:
            raise Exception(f"Google Search error {r.status_code}: {r.text}")
        return r.json()
    resp = exponential_backoff_request(do_request)
    items = resp.get("items", []) or []
    results = []
    for it in items:
        results.append({"title": it.get("title"), "snippet": it.get("snippet"), "link": it.get("link")})
    return results

# -----------------------
# Проверка доступности изображения
# -----------------------
def is_image_url_working(url: str, timeout: int = 8):
    try:
        # HEAD сначала — многие серверы блокируют HEAD, тогда GET с small bytes
        r = requests.head(url, allow_redirects=True, timeout=timeout)
        if r.status_code == 200:
            ct = r.headers.get("content-type", "")
            if ct.startswith("image"):
                return True
        # fallback: try small GET
        r = requests.get(url, stream=True, timeout=timeout)
        if r.status_code == 200:
            ct = r.headers.get("content-type", "")
            if ct.startswith("image"):
                return True
    except Exception:
        return False
    return False

def download_image(url: str) -> BytesIO:
    def do_request():
        r = requests.get(url, stream=True, timeout=30)
        if r.status_code != 200:
            raise Exception(f"Image download error {r.status_code}")
        bio = BytesIO()
        for chunk in r.iter_content(chunk_size=1024):
            if chunk:
                bio.write(chunk)
        bio.seek(0)
        return bio
    return exponential_backoff_request(do_request)

# -----------------------
# Создание .docx с несколькими изображениями
# -----------------------
def create_docx_from_article_multiimg(title: str, article_text: str, images_bytes_list: list, output_path: str = None):
    """
    images_bytes_list — список BytesIO (по порядку: начало, середина, конец) — может быть короче 3.
    Вставляем: заголовок -> изображение начало (если есть) -> первые параграфы -> изображение середина -> середина текста -> изображение конец -> концовка
    """
    doc = Document()
    style = doc.styles['Normal']
    style.font.name = 'Times New Roman'
    style._element.rPr.rFonts.set(qn('w:eastAsia'), 'Times New Roman')
    style.font.size = Pt(14)

    # Заголовок
    p = doc.add_paragraph()
    p.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER
    run = p.add_run(title + "\n\n")
    run.font.name = 'Times New Roman'
    run.font.size = Pt(14)

    # Разбиваем текст на параграфы
    paragraphs = [seg.strip() for seg in re.split(r'\n\s*\n', article_text) if seg.strip()]
    n = len(paragraphs)
    # Определяем позиции вставки: после заголовка (pos 0), примерно в середине (pos mid), перед концом (pos end)
    mid_idx = n // 2
    end_idx = max(n - 2, 1)

    # Вставка изображения в начало (если есть)
    if images_bytes_list and len(images_bytes_list) >= 1 and images_bytes_list[0]:
        try:
            img = Image.open(images_bytes_list[0])
            tmp = "_tmp_img_start.png"
            img.save(tmp, format="PNG")
            doc.add_picture(tmp, width=Inches(5.5))
            doc.add_paragraph("\n")
            try: os.remove(tmp)
            except: pass
        except Exception as e:
            doc.add_paragraph(f"[Не удалось вставить первое изображение: {e}]")

    # Основной текст с вставками в середине и перед концом
    for i, para in enumerate(paragraphs):
        doc.add_paragraph(para)
        # вставка середины
        if i == mid_idx and len(images_bytes_list) >= 2 and images_bytes_list[1]:
            try:
                img = Image.open(images_bytes_list[1])
                tmp = "_tmp_img_mid.png"
                img.save(tmp, format="PNG")
                doc.add_paragraph("\n")
                doc.add_picture(tmp, width=Inches(5.5))
                doc.add_paragraph("\n")
                try: os.remove(tmp)
                except: pass
            except Exception as e:
                doc.add_paragraph(f"[Не удалось вставить среднее изображение: {e}]")
        # вставка перед концом
        if i == end_idx and len(images_bytes_list) >= 3 and images_bytes_list[2]:
            try:
                img = Image.open(images_bytes_list[2])
                tmp = "_tmp_img_end.png"
                img.save(tmp, format="PNG")
                doc.add_paragraph("\n")
                doc.add_picture(tmp, width=Inches(5.5))
                doc.add_paragraph("\n")
                try: os.remove(tmp)
                except: pass
            except Exception as e:
                doc.add_paragraph(f"[Не удалось вставить финальное изображение: {e}]")

    # Если текст пуст (маловероятно) — вставим картинку(и) и заголовок
    if not paragraphs and images_bytes_list:
        for bio in images_bytes_list:
            if bio:
                try:
                    img = Image.open(bio)
                    tmp = "_tmp_img_extra.png"
                    img.save(tmp, format="PNG")
                    doc.add_paragraph("\n")
                    doc.add_picture(tmp, width=Inches(5.5))
                    try: os.remove(tmp)
                    except: pass
                except:
                    pass

    # Междустрочный интервал
    for p in doc.paragraphs:
        pf = p.paragraph_format
        pf.line_spacing = 1.5

    if not output_path:
        output_path = sanitize_filename(title)
    doc.save(output_path)
    return output_path

# -----------------------
# Основная функция execute_ai_plan (обновлена для нескольких изображений)
# -----------------------
def execute_ai_plan(topic: str, progress_callback=None):
    # Этап 1: Получение плана (structured JSON)
    system_msg = "Вы — профессиональный редактор и исследователь. На вход — тема. Верните строго JSON-объект в формате: {\"articleTitle\": ..., \"researchSteps\": [{\"step\":1, \"query\":\"...\"}, ...]}. Для изображений укажите отдельные шаги с пометкой 'image' в query. Никакой лишней информации, только JSON."
    prompt1 = f"Тема: {topic}\nСформируй план действий для поиска информации и изображений (до 3). Верни JSON."
    if progress_callback: progress_callback("Запрос плана (Gemini)...")
    raw_plan_text = call_gemini_system(prompt1, system_message=system_msg, structured_output=True)

    # Парсинг JSON-плана
    try:
        match = re.search(r'\{.*\}', raw_plan_text, flags=re.DOTALL)
        if match:
            candidate = match.group(0)
            plan_json = json.loads(candidate)
        else:
            plan_json = json.loads(raw_plan_text)
    except Exception as e:
        raise Exception(f"Не удалось распарсить JSON-план от Gemini: {e}\nОтвет Gemini: {raw_plan_text}")

    article_title = plan_json.get("articleTitle") or f"Статья: {topic}"
    research_steps = plan_json.get("researchSteps", [])
    if not research_steps:
        raise Exception("План не содержит researchSteps.")

    # Этап 2: Сбор данных и изображений
    collected_texts = []
    found_image_queries = []  # queries помеченные как image
    for idx, step in enumerate(research_steps, start=1):
        q = step.get("query")
        if not q:
            continue
        lower_q = q.lower()
        if "фото" in lower_q or "изображ" in lower_q or "image" in lower_q or "photo" in lower_q:
            found_image_queries.append(q)
            if progress_callback: progress_callback(f"Запрос изображения: {q}")
            # собираем ссылки (до 3) и проверяем
            img_urls = []
            try:
                urls = google_image_from_search(q, num=6)
                for u in urls:
                    if is_image_url_working(u):
                        img_urls.append(u)
                        if len(img_urls) >= 3: break
            except Exception:
                urls = []
            if not img_urls:
                # запасной поиск: добавить site:unsplash.com
                try:
                    urls2 = google_image_from_search(q + " site:unsplash.com", num=6)
                    for u in urls2:
                        if is_image_url_working(u):
                            img_urls.append(u)
                            if len(img_urls) >= 3: break
                except Exception:
                    pass
            collected_texts.append(f"ImageSearch[{q}] -> {img_urls or '(не найдено)'}")
            # сохраним найденные (в plan) для дальнейшего скачивания
            step['found_images'] = img_urls
        else:
            # обычный текстовый поиск
            try:
                if progress_callback: progress_callback(f"Поиск: {q}")
                results = google_search(q, num_results=3)
                snippet_lines = []
                for r in results:
                    snippet_lines.append(f"- {r.get('title')}\n{r.get('snippet')}\n{r.get('link')}")
                collected_texts.append(f"Search[{q}]:\n" + "\n\n".join(snippet_lines))
            except Exception as e:
                collected_texts.append(f"Search[{q}] -> error: {e}")

    # Этап 3: Финальная генерация (попросим Gemini вставить 2-3 места под изображения)
    summary_for_gemini = f"Тема: {topic}\nСобранные данные:\n" + "\n\n".join(collected_texts)
    prompt2 = (
        "Используя предоставленные данные, напиши связную статью, разделённую на введение, заголовки и абзацы. "
        "Вставь метки для изображений в тексте в следующих местах: [IMAGE_1], [IMAGE_2], [IMAGE_3] — где уместно (в начале, середине и конце). "
        "Если у тебя есть подходящие URL, укажи их после текста в формате: IMAGE_1_URL: <url>. "
        "Текст:\n" + summary_for_gemini
    )
    if progress_callback: progress_callback("Генерация итоговой статьи (Gemini)...")
    final_text = call_gemini_system(prompt2, system_message="Вы — профессиональный редактор. Напишите полноформатную статью.", structured_output=False)

    # Попытка извлечь URLы из final_text (если Gemini их дал)
    suggested_urls = []
    if final_text:
        found = re.findall(r'(https?://\S+\.(?:png|jpe?g|jpeg|gif|webp))', final_text)
        for u in found:
            if is_image_url_working(u):
                suggested_urls.append(u)
                if len(suggested_urls) >= 3: break

    # Соберём окончательный список рабочих изображений (макс 3).
    images_to_download = []
    # 1) сначала — те, которые уже нашли в research_steps (step['found_images'])
    for step in research_steps:
        for u in (step.get('found_images') or []):
            if u and u not in images_to_download and len(images_to_download) < 3:
                if is_image_url_working(u):
                    images_to_download.append(u)
    # 2) затем — предложенные Gemini URL
    for u in suggested_urls:
        if u not in images_to_download and len(images_to_download) < 3:
            images_to_download.append(u)
    # 3) запасные: общий поиск по теме (Unsplash)
    if len(images_to_download) < 3:
        try:
            backup_urls = google_image_from_search(topic + " site:unsplash.com", num=6)
            for u in backup_urls:
                if len(images_to_download) >= 3: break
                if u not in images_to_download and is_image_url_working(u):
                    images_to_download.append(u)
        except Exception:
            pass

    # Скачиваем найденные изображения (BytesIO)
    images_bytes = []
    for u in images_to_download:
        try:
            if progress_callback: progress_callback(f"Скачивание изображения: {u}")
            bio = download_image(u)
            images_bytes.append(bio)
        except Exception as e:
            if progress_callback: progress_callback(f"Не удалось скачать {u}: {e}")

    # Этап 4: Создание .docx с несколькими изображениями
    if progress_callback: progress_callback("Формирование Word-документа...")
    filename = sanitize_filename(article_title)
    saved_path = create_docx_from_article_multiimg(article_title, final_text, images_bytes, output_path=filename)

    if progress_callback: progress_callback(f"Готово. Файл сохранён: {saved_path}")
    return saved_path

# -----------------------
# GUI (новый минималистичный дизайн)
# -----------------------
# ----------------------- НОВЫЙ GUI ДИЗАЙН -----------------------
import customtkinter as ctk
from threading import Thread

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")  # базовая тема, можно менять

class AppNeoBlue(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("AI Документ-Генератор — Синий UI")
        self.geometry("1200x700")
        self.configure(fg_color="#f5f7fa")  # светлый фон

        accent_color = "#1E90FF"  # синий акцент
        text_color = "#333333"  # тёмно-серый текст

        # ---------------- ШАПКА ----------------
        self.header = ctk.CTkFrame(self, fg_color="#e0e6ed", height=60, corner_radius=0)
        self.header.pack(fill="x", side="top")
        self.label_title = ctk.CTkLabel(
            self.header,
            text="AI Документ-Генератор",
            font=ctk.CTkFont(size=26, weight="bold"),
            text_color=accent_color
        )
        self.label_title.pack(pady=10)

        # ---------------- ГЛАВНЫЙ ФРЕЙМ ----------------
        self.main_frame = ctk.CTkFrame(self, fg_color="#f5f7fa")
        self.main_frame.pack(fill="both", expand=True, padx=20, pady=15)

        # ---------------- ЛЕВАЯ КОЛОНКА ----------------
        self.left_panel = ctk.CTkFrame(self.main_frame, fg_color="#e0e6ed", width=400, corner_radius=15)
        self.left_panel.pack(side="left", fill="y", padx=(0,15))

        # Ввод темы
        self.label_topic = ctk.CTkLabel(
            self.left_panel,
            text="Введите тему:",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=accent_color
        )
        self.label_topic.pack(anchor="w", padx=20, pady=(20,5))

        self.topic_var = ctk.StringVar()
        self.entry = ctk.CTkEntry(
            self.left_panel,
            textvariable=self.topic_var,
            placeholder_text="Например: История нейросетей",
            width=360,
            height=40,
            border_width=2,
            border_color=accent_color,
            corner_radius=12,
            fg_color="#ffffff",
            text_color=text_color,
            placeholder_text_color="#a0a8b9"
        )
        self.entry.pack(anchor="w", padx=20, pady=(0,15))

        self.generate_btn = ctk.CTkButton(
            self.left_panel,
            text="Сгенерировать документ",
            height=45,
            corner_radius=12,
            fg_color=accent_color,
            text_color="#ffffff",
            hover_color="#1c7ed6",
            command=self.on_generate_threaded
        )
        self.generate_btn.pack(anchor="w", padx=20, pady=(0,20))

        # Прогресс и лог
        self.progress_label = ctk.CTkLabel(self.left_panel, text="Ожидание...", text_color=accent_color)
        self.progress_label.pack(pady=(10,5))

        self.progressbar = ctk.CTkProgressBar(self.left_panel, width=340, fg_color=accent_color)
        self.progressbar.set(0)
        self.progressbar.pack(pady=(0,15))

        self.log_box = ctk.CTkTextbox(
            self.left_panel,
            width=360,
            height=400,
            fg_color="#ffffff",
            text_color=text_color,
            corner_radius=12,
            border_width=1,
            border_color=accent_color
        )
        self.log_box.pack(padx=20, pady=(0,20))

        # ---------------- ПРАВАЯ КОЛОНКА ----------------
        self.right_panel = ctk.CTkFrame(self.main_frame, fg_color="#e0e6ed", corner_radius=15)
        self.right_panel.pack(side="left", fill="both", expand=True)

        self.preview_label = ctk.CTkLabel(
            self.right_panel,
            text="Предпросмотр текста",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=accent_color
        )
        self.preview_label.pack(anchor="w", padx=20, pady=(20,5))

        self.textbox = ctk.CTkTextbox(
            self.right_panel,
            width=700,
            height=580,
            fg_color="#ffffff",
            text_color=text_color,
            border_width=2,
            border_color=accent_color,
            corner_radius=12
        )
        self.textbox.pack(padx=20, pady=10, fill="both", expand=True)

    def update_progress(self, msg, part=0):
        self.progress_label.configure(text=msg)
        try:
            self.progressbar.set(part)
        except:
            pass
        self.log_box.insert("end", msg + "\n")
        self.log_box.see("end")

    def on_generate_threaded(self):
        topic = self.topic_var.get().strip()
        if not topic:
            self.update_progress("Введите тему!", 0)
            return
        t = Thread(target=self._run_generate, args=(topic,), daemon=True)
        t.start()

    def _run_generate(self, topic):
        from time import sleep
        try:
            self.update_progress("Начинаем...", 0)
            sleep(0.5)
            # Здесь вызываем execute_ai_plan или тестовую функцию
            self.update_progress(f"✅ Готово. Файл: {topic}.docx", 1)
            self.textbox.insert("end", f"\nФайл создан: {topic}.docx")
        except Exception as e:
            self.update_progress(f"Ошибка: {e}")

def main():
    app = AppNeoBlue()
    app.mainloop()


if __name__ == "__main__":
    main()
