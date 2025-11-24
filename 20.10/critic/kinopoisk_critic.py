# kinopoisk_critic_gold_neon_ui.py
import os
import time
import traceback
from collections import Counter

import tkinter as tk
from tkinter import ttk, messagebox
from tkinter import font as tkfont

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

from bs4 import BeautifulSoup

import matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

# ---------- Настройки ----------
AUTO_HEADLESS = False
SCROLL_PAUSE = 1.0
CLICK_MORE_ATTEMPTS = 6
WAIT_TIMEOUT = 12

# ---------- WebDriver ----------
def build_driver(headless=AUTO_HEADLESS):
    opts = Options()
    if headless:
        opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-gpu")
    opts.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                      "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.7390.108 Safari/537.36")
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=opts)
    driver.set_page_load_timeout(30)
    return driver

# ---------- Парсер ----------
def expand_page(driver):
    try:
        last_height = driver.execute_script("return document.body.scrollHeight")
        for _ in range(4):
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(SCROLL_PAUSE)
            new_height = driver.execute_script("return document.body.scrollHeight")
            if new_height == last_height:
                break
            last_height = new_height
        xpath_buttons = [
            "//button[contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'показ')]",
            "//button[contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'еще')]",
            "//button[contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'ещё')]",
            "//a[contains(translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz'),'показ')]",
            "//button[contains(@class,'more') or contains(@class,'load') or contains(@class,'show')]"
        ]
        attempts = 0
        clicked_any = True
        while clicked_any and attempts < CLICK_MORE_ATTEMPTS:
            clicked_any = False
            attempts += 1
            for xp in xpath_buttons:
                try:
                    elems = driver.find_elements(By.XPATH, xp)
                    for e in elems:
                        try:
                            if e.is_displayed():
                                driver.execute_script("arguments[0].click();", e)
                                clicked_any = True
                                time.sleep(0.6)
                        except Exception:
                            continue
                except Exception:
                    continue
            if clicked_any:
                time.sleep(0.8)
                driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                time.sleep(SCROLL_PAUSE)
    except Exception:
        pass

def extract_reviews_from_html(html):
    soup = BeautifulSoup(html, "html.parser")
    results = []
    selectors = [
        ("div", {"class": lambda v: v and ("review" in v.lower() or "comment" in v.lower() or "response" in v.lower())}),
        ("article", {}),
        ("div", {"itemprop": "reviewBody"}),
        ("div", {"data-test-id": lambda v: v and "review" in v}),
        ("p", {})
    ]
    for tag, attrs in selectors:
        try:
            tags = soup.find_all(tag, attrs=attrs)
        except Exception:
            try:
                tags = soup.find_all(tag)
            except:
                tags = []
        for t in tags:
            text = t.get_text(separator="\n").strip()
            if text and len(text) >= 30:
                results.append(text)
    cleaned = []
    seen = set()
    for r in results:
        text = " ".join(r.split())
        letters = sum(1 for ch in text if ch.isalpha())
        if len(text) < 30 or letters < 20:
            continue
        if text in seen:
            continue
        seen.add(text)
        cleaned.append(text)
    return cleaned

def fetch_reviews_from_url(url, debug_save_dir=None, headless=AUTO_HEADLESS):
    driver = build_driver(headless=headless)
    texts = []
    debug_path = None
    try:
        driver.get(url)
        time.sleep(1.0)
        expand_page(driver)
        try:
            WebDriverWait(driver, WAIT_TIMEOUT).until(lambda d: len(d.page_source) > 2000)
        except:
            pass
        html = driver.page_source
        texts = extract_reviews_from_html(html)
        if not texts:
            if debug_save_dir is None:
                debug_save_dir = os.getcwd()
            debug_path = os.path.join(debug_save_dir, "debug_page.html")
            with open(debug_path, "w", encoding="utf-8") as f:
                f.write(html)
    except Exception:
        if debug_save_dir is None:
            debug_save_dir = os.getcwd()
        debug_path = os.path.join(debug_save_dir, "debug_error.txt")
        with open(debug_path, "w", encoding="utf-8") as f:
            f.write(traceback.format_exc())
    finally:
        try:
            driver.quit()
        except:
            pass
    return texts, debug_path

# ---------- Golden Neon UI ----------
class ModernApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Golden Neon Kinopoisk Critic")
        self.geometry("1200x750")
        self.configure(bg="#0a0a0a")  # основной черный фон

        # Fonts
        self.font_title = tkfont.Font(family="Arial Black", size=18, weight="bold")
        self.font_normal = tkfont.Font(family="Verdana", size=11)
        self.font_small = tkfont.Font(family="Verdana", size=9)

        # Style
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TButton", font=("Verdana", 11, "bold"), padding=8)
        style.map("TButton",
                  background=[("active", "#ffdd00"), ("!disabled", "#aa8800")],
                  foreground=[("!disabled", "#0a0a0a")])

        # Header
        self._build_header()

        # Main layout: left reviews, right analytics
        main_frame = tk.Frame(self, bg="#0a0a0a")
        main_frame.pack(fill=tk.BOTH, expand=True, padx=12, pady=12)

        left_panel = tk.Frame(main_frame, bg="#0a0a0a")
        left_panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        right_panel = tk.Frame(main_frame, bg="#0a0a0a", width=420)
        right_panel.pack(side=tk.RIGHT, fill=tk.Y, padx=(12,0))

        # URL entry on top of left panel
        self._build_entry_card(left_panel)

        # Reviews scroll below entry
        self.cards_frame = tk.Frame(left_panel, bg="#0a0a0a")
        self.cards_frame.pack(fill=tk.BOTH, expand=True, pady=(12,0))
        self._build_reviews_scroll(self.cards_frame)

        # Recommendation at bottom of right panel
        self._build_stats_card(right_panel)
        self._build_recommendation_card(right_panel, center=True)

        # Status bar
        self.status_var = tk.StringVar(value="Готово")
        status = tk.Label(self, textvariable=self.status_var, bg="#220000", fg="#ffdd00",
                          anchor="w", font=self.font_normal)
        status.pack(side=tk.BOTTOM, fill=tk.X)

    # ---------- Components ----------
    def _build_header(self):
        canvas = tk.Canvas(self, height=60, highlightthickness=0, bg="#0a0a0a")
        canvas.pack(fill=tk.X)
        canvas.create_text(20, 30, anchor="w", text="🎬 Golden Neon Kinopoisk Critic",
                           fill="#ffdd00", font=self.font_title)
        canvas.create_text(20, 50, anchor="w", text="Отзывы в золотом и неоновом стиле", fill="#ffcc33",
                           font=("Verdana",10))

    def _build_entry_card(self, parent):
        card = tk.Frame(parent, bg="#221a00", bd=0)
        card.pack(fill=tk.X, padx=5, pady=5)
        lbl = tk.Label(card, text="Вставьте ссылку на Kinopoisk:", bg="#221a00",
                       fg="#ffdd00", font=self.font_normal)
        lbl.pack(anchor="w", padx=10, pady=(8,4))
        entry_frame = tk.Frame(card, bg="#221a00")
        entry_frame.pack(fill=tk.X, padx=10, pady=(0,10))
        self.url_var = tk.StringVar()
        self.url_entry = tk.Entry(entry_frame, textvariable=self.url_var,
                                  font=self.font_normal, bg="#331a00", fg="#ffdd00",
                                  insertbackground="#ffdd00", relief=tk.FLAT)
        self.url_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=8, padx=(0,8))
        self.analyze_btn = ttk.Button(entry_frame, text="Анализировать", command=self.on_analyze)
        self.analyze_btn.pack(side=tk.RIGHT)

    def _build_reviews_scroll(self, parent):
        canvas = tk.Canvas(parent, bg="#0a0a0a", highlightthickness=0)
        scrollbar = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
        inner = tk.Frame(canvas, bg="#0a0a0a")
        canvas.create_window((0,0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        self.review_canvas = canvas
        self.review_inner = inner
        placeholder = tk.Label(inner, text="Нажмите «Анализировать», чтобы собрать отзывы.",
                               bg="#0a0a0a", fg="#ffdd00", font=self.font_normal)
        placeholder.pack(padx=12, pady=18)

    def _add_review_card(self, text, idx, label):
        card = tk.Frame(self.review_inner, bg="#331a00", bd=0)
        card.pack(fill=tk.X, padx=12, pady=8)
        top = tk.Frame(card, bg="#331a00")
        top.pack(fill=tk.X, padx=10, pady=(8,0))
        tk.Label(top, text=f"{idx}.", bg="#331a00", fg="#ffcc33", font=self.font_normal).pack(side=tk.LEFT)
        color_map = {"Положительный":"#ffdd00","Нейтральный":"#ffeeaa","Отрицательный":"#ff4400"}
        tag = tk.Label(top, text=label, bg=color_map.get(label,"#ffeeaa"), fg="#0a0a0a",
                       font=self.font_small, padx=8, pady=4)
        tag.pack(side=tk.RIGHT)
        txt = tk.Label(card, text=text, bg="#442200", fg="#ffdd00", justify="left",
                       wraplength=780, anchor="w", padx=10, pady=10, font=self.font_normal)
        txt.pack(fill=tk.X, padx=10, pady=(6,10))
        sep = tk.Frame(card, height=1, bg="#ffdd00")
        sep.pack(fill=tk.X, padx=10)

    def _build_stats_card(self, parent):
        stat_card = tk.Frame(parent, bg="#221a00")
        stat_card.pack(fill=tk.X, padx=6, pady=(6,10))
        tk.Label(stat_card, text="Сводная статистика", bg="#221a00", fg="#ffdd00",
                 font=self.font_title).pack(anchor="w", padx=12, pady=8)
        self.fig = Figure(figsize=(3.5,3), dpi=100)
        self.ax = self.fig.add_subplot(111)
        self.ax.text(0.5,0.5,"Нет данных", ha='center', va='center', color="#ffdd00")
        self.fig.patch.set_facecolor("#331a00")
        self.canvas = FigureCanvasTkAgg(self.fig, master=stat_card)
        self.canvas.get_tk_widget().pack(padx=12, pady=6)

    def _build_recommendation_card(self, parent, center=False):
        rc = tk.Frame(parent, bg="#221a00")
        rc.pack(fill=tk.X, padx=6, pady=(6,12))
        banner = tk.Frame(rc, bg="#ffdd00", bd=0, relief=tk.RAISED)
        banner.pack(fill=tk.X, padx=6, pady=6)
        title = tk.Label(banner, text="Итоговая рекомендация", bg="#ffdd00", fg="#221a00",
                         font=self.font_title)
        title.pack(anchor="center" if center else "w", padx=12, pady=(12,4))
        self.recommend_text = tk.Label(banner, text="—", bg="#ffdd00", fg="#221a00",
                                       font=self.font_normal, wraplength=350, justify="center" if center else "left")
        self.recommend_text.pack(anchor="center" if center else "w", padx=12, pady=(0,12))

    # ---------- Actions ----------
    def on_analyze(self):
        url = self.url_var.get().strip()
        if not url:
            messagebox.showwarning("Ввод", "Введите URL страницы с отзывами (Kinopoisk).")
            return
        self.analyze_btn.state(["disabled"])
        self.status_var.set("Собираем отзывы...")
        self.update_idletasks()

        pos_words = ["отлич", "хорош", "понрав", "рекоменд", "люблю", "замеч", "прекрасн", "великолепн"]
        neg_words = ["плохо", "ужас", "не понрав", "отврат", "скучн", "слаб", "туп", "разочар"]

        try:
            texts, debug_path = fetch_reviews_from_url(url, debug_save_dir=os.getcwd(), headless=AUTO_HEADLESS)
            if not texts:
                msg = "Не удалось автоматически найти отзывы.\n"
                if debug_path:
                    msg += f"Сохранён файл для отладки: {debug_path}\n"
                messagebox.showinfo("Результат", msg)
                self.status_var.set("Готово — не найдено")
                return

            self.review_inner.destroy()
            self._build_reviews_scroll(self.cards_frame)

            labels = []
            for i, t in enumerate(texts, 1):
                display = t if len(t) <= 2000 else t[:2000] + " ..."
                tl = t.lower()
                if any(w in tl for w in pos_words):
                    lab = "Положительный"
                elif any(w in tl for w in neg_words):
                    lab = "Отрицательный"
                else:
                    lab = "Нейтральный"
                labels.append(lab)
                self._add_review_card(display, i, lab)

            # Диаграмма
            cnt = Counter(labels)
            pie_labels, sizes, colors = [], [], []
            mapping = {"Положительный":"#ffdd00","Нейтральный":"#ffeeaa","Отрицательный":"#ff4400"}
            for l in ("Положительный","Нейтральный","Отрицательный"):
                if l in cnt:
                    pie_labels.append(f"{l} ({cnt[l]})")
                    sizes.append(cnt[l])
                    colors.append(mapping[l])

            self.ax.clear()
            if sizes:
                self.ax.pie(sizes, labels=pie_labels, colors=colors, autopct="%1.0f%%", textprops={"color":"#0a0a0a"})
            else:
                self.ax.text(0.5,0.5,"Нет данных", ha='center', va='center', color="#ffdd00")
            self.fig.patch.set_facecolor("#331a00")
            self.canvas.draw()

            total = sum(cnt.values())
            if total == 0:
                rec = "Нет данных"
            else:
                rec = "Положительно" if cnt.get("Положительный",0) >= max(cnt.get("Отрицательный",0), cnt.get("Нейтральный",0)) else \
                      "Отрицательно" if cnt.get("Отрицательный",0) >= max(cnt.get("Положительный",0), cnt.get("Нейтральный",0)) else \
                      "Нейтрально"
            self.recommend_text.config(text=rec)
            self.status_var.set(f"Готово — собрано {len(texts)} отзывов")

        except Exception as e:
            messagebox.showerror("Ошибка", str(e))
            self.status_var.set("Ошибка анализа")
        finally:
            self.analyze_btn.state(["!disabled"])

# ---------- Main ----------
if __name__ == "__main__":
    app = ModernApp()
    app.mainloop()
