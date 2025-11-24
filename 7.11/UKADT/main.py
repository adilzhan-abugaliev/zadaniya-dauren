import tkinter as tk
from tkinter import ttk, messagebox
import requests
import pandas as pd
import io
import os
from datetime import datetime
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
from openpyxl.chart import LineChart, Reference
from openpyxl.utils.dataframe import dataframe_to_rows

from config import GEMINI_API_KEY, GEMINI_API_URL

class GeminiApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Gemini Neon Panel")
        self.root.geometry("950x850")
        self.root.configure(bg="#0A0F2F")  # основной фон темно-синий

        self.output_dir = os.getcwd()

        style = ttk.Style()
        style.theme_use("clam")

        # Новая цветовая схема
        bg = "#0A0F2F"
        panel = "#1F2233"
        accent = "#00FFFF"      # голубой неон
        secondary = "#FF66FF"   # розово-фиолетовый
        text = "#E0E0E0"
        entry_bg = "#101220"

        # Стили
        style.configure("TLabel", background=bg, foreground=text, font=("Segoe UI", 11))
        style.configure("Panel.TFrame", background=panel, relief="ridge", borderwidth=2)
        style.configure("TEntry", fieldbackground=entry_bg, foreground=text, bordercolor=accent)
        style.configure("TButton",
                        background=panel,
                        foreground=accent,
                        font=("Segoe UI", 12, "bold"),
                        borderwidth=2,
                        padding=8)
        style.map("TButton",
                  background=[("active", "#003344")],
                  foreground=[("active", secondary)],
                  bordercolor=[("active", accent)]
                 )

        # Заголовок
        title = tk.Label(root, text="Gemini Neon Control", font=("Segoe UI", 24, "bold"), bg=bg, fg=accent)
        title.pack(pady=15)

        # Верхняя панель: имя файла и кнопка генерации
        top_frame = tk.Frame(root, bg=bg)
        top_frame.pack(fill="x", padx=20)

        tk.Label(top_frame, text="Имя файла отчёта:", bg=bg, fg=text, font=("Segoe UI", 12)).pack(side="left", padx=5)
        self.filename_var = tk.StringVar(value="report")
        ttk.Entry(top_frame, textvariable=self.filename_var, width=35).pack(side="left", padx=5)

        self.generate_btn = ttk.Button(top_frame, text="Запустить AI", command=self.send_request)
        self.generate_btn.pack(side="left", padx=15)

        # Боковая панель: кнопки вертикально
        side_frame = tk.Frame(root, bg=panel, relief="ridge", bd=3)
        side_frame.pack(side="left", fill="y", padx=20, pady=10)

        self.clear_btn = ttk.Button(side_frame, text="Очистить", command=self.clear_input)
        self.clear_btn.pack(pady=10, padx=5, fill="x")
        self.copy_log_btn = ttk.Button(side_frame, text="Копировать журнал", command=self.copy_log)
        self.copy_log_btn.pack(pady=10, padx=5, fill="x")

        # Основная панель ввода
        input_frame = tk.Frame(root, bg=panel, relief="ridge", bd=3)
        input_frame.pack(fill="both", expand=True, padx=(10,20), pady=10)

        tk.Label(input_frame, text="Введите команду AI:", bg=panel, fg=text, font=("Segoe UI", 12)).pack(anchor="w", padx=10, pady=6)
        self.text_input = tk.Text(input_frame, height=8, bg=entry_bg, fg=text,
                                  insertbackground=accent, font=("Consolas", 12), wrap="word", borderwidth=1)
        self.text_input.pack(fill="both", expand=True, padx=10, pady=10)

        # Лог снизу
        log_frame = tk.Frame(root, bg=panel, relief="ridge", bd=3)
        log_frame.pack(fill="both", expand=True, padx=20, pady=10)
        tk.Label(log_frame, text="Системный журнал", font=("Segoe UI", 12, "bold"), bg=panel, fg=secondary).pack(pady=6)
        self.log_text = tk.Text(log_frame, height=14, bg="#0A0F2F", fg=accent,
                                insertbackground=accent, font=("Consolas", 10), wrap="word", borderwidth=0)
        self.log_text.pack(padx=12, pady=8, fill="both", expand=True)


    def log(self, message):
        self.log_text.insert(tk.END, message + "\n")
        self.log_text.see(tk.END)

    def clear_input(self):
        self.text_input.delete("1.0", tk.END)

    def copy_log(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(self.log_text.get("1.0", tk.END).strip())
        messagebox.showinfo("Скопировано", "Журнал скопирован в буфер обмена.")

    def send_request(self):
        prompt = self.text_input.get("1.0", tk.END).strip()
        if not prompt:
            messagebox.showwarning("Ошибка", "Введите текст запроса.")
            return

        filename = self.filename_var.get().strip() or "отчёт"
        file_path = os.path.join(self.output_dir, f"{filename}.xlsx")

        self.log("Отправка запроса к Gemini...")

        headers = {"Content-Type": "application/json"}
        params = {"key": GEMINI_API_KEY}

        payload = {
            "contents": [{
                "parts": [{
                    "text": (
                        f"Ты аналитик данных. Используй официальные источники или реалистичные усреднения. "
                        f"Сформируй таблицу CSV по запросу: {prompt}. "
                        f"Колонки: 'Месяц' и 'Значение', 12 строк. "
                        f"Без текста, только CSV."
                    )
                }]
            }]
        }

        try:
            response = requests.post(GEMINI_API_URL, headers=headers, params=params, json=payload, timeout=60)
            if response.status_code != 200:
                self.log(f"Ошибка: {response.status_code}\n{response.text}")
                return

            data = response.json()
            text = data['candidates'][0]['content']['parts'][0]['text']

            cleaned = [line.strip() for line in text.splitlines() if "," in line or ";" in line or "|" in line]
            if not cleaned:
                self.log("Ошибка: Gemini вернул не таблицу.")
                return

            text = "\n".join(cleaned).replace("|", ",").replace(";", ",")

            df = pd.read_csv(io.StringIO(text), sep=",")
            df.columns = ["Месяц", "Значение"]
            df["Значение"] = pd.to_numeric(df["Значение"], errors="coerce").fillna(0)

            wb = Workbook()
            ws = wb.active
            ws.title = "Аналитика"

            ws["A1"] = f"Отчёт по запросу: {prompt}"
            ws["A2"] = f"Источник: Gemini AI | {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"

            header_fill = PatternFill(start_color="00FFFF", fill_type="solid")
            odd_fill = PatternFill(start_color="222233", fill_type="solid")
            even_fill = PatternFill(start_color="111122", fill_type="solid")
            bold_font = Font(bold=True, color="000000")
            thin_border = Border(left=Side(style='thin'), right=Side(style='thin'),
                                 top=Side(style='thin'), bottom=Side(style='thin'))
            center_alignment = Alignment(horizontal="center")

            start_row = 5
            for r_idx, r in enumerate(dataframe_to_rows(df, index=False, header=True), start=start_row):
                ws.append(r)
                for c_idx in range(1, len(r)+1):
                    cell = ws.cell(row=r_idx, column=c_idx)
                    cell.alignment = center_alignment
                    cell.border = thin_border
                    cell.fill = header_fill if r_idx == start_row else (odd_fill if r_idx % 2 == 0 else even_fill)
                    if r_idx == start_row:
                        cell.font = bold_font

            chart = LineChart()
            chart.title = f"График: {prompt}"
            data_ref = Reference(ws, min_col=2, min_row=start_row, max_row=start_row+len(df))
            cats_ref = Reference(ws, min_col=1, min_row=start_row+1, max_row=start_row+len(df))
            chart.add_data(data_ref, titles_from_data=True)
            chart.set_categories(cats_ref)
            ws.add_chart(chart, "E5")

            wb.save(file_path)
            self.log(f"Готово. Файл сохранён: {file_path}")

        except Exception as e:
            self.log(f"Ошибка: {e}")


if __name__ == "__main__":
    root = tk.Tk()
    app = GeminiApp(root)
    root.mainloop()
