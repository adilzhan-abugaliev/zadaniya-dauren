import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from threading import Thread
import os
from gemini_client import get_gemini_data, GeminiClientError
from data_processing import normalize_to_table
from excel_generator import generate_excel
from config import DEFAULT_OUTPUT_DIR

class App:
    def __init__(self, master):
        self.master = master
        master.title('УКАТД — Универсальный Когнитивный Анализатор Табличных Данных')
        master.geometry('900x300')

        self.frame = ttk.Frame(master, padding=12)
        self.frame.pack(fill='both', expand=True)

        ttk.Label(self.frame, text='Запрос (на русском или английском):').pack(anchor='w')
        self.query_var = tk.StringVar()
        self.query_entry = ttk.Entry(self.frame, textvariable=self.query_var, width=120)
        self.query_entry.pack(fill='x', pady=6)

        self.btn_frame = ttk.Frame(self.frame)
        self.btn_frame.pack(fill='x', pady=6)

        self.out_button = ttk.Button(self.btn_frame, text='Выбрать папку для сохранения', command=self.choose_folder)
        self.out_button.pack(side='left')

        self.run_button = ttk.Button(self.btn_frame, text='Собрать и сгенерировать Excel', command=self.run)
        self.run_button.pack(side='left', padx=8)

        self.status = ttk.Label(self.frame, text=f'Выходная папка: {DEFAULT_OUTPUT_DIR}')
        self.status.pack(anchor='w', pady=6)

        self.progress = ttk.Progressbar(self.frame, mode='indeterminate')
        self.progress.pack(fill='x')

        self.output_dir = DEFAULT_OUTPUT_DIR

    def choose_folder(self):
        d = filedialog.askdirectory(initialdir=os.getcwd())
        if d:
            self.output_dir = d
            self.status.config(text=f'Выходная папка: {self.output_dir}')

    def run(self):
        query = self.query_var.get().strip()
        if not query:
            messagebox.showwarning('Ошибка', 'Введите запрос')
            return
        self.progress.start(10)
        self.run_button.config(state='disabled')
        Thread(target=self._worker, args=(query,), daemon=True).start()

    def _worker(self, query):
        try:
            raw = get_gemini_data(query)
            table = normalize_to_table(raw)
            out_path = filedialog.asksaveasfilename(defaultextension='.xlsx', initialdir=self.output_dir,
                                                   filetypes=[('Excel files', '*.xlsx')])
            if not out_path:
                self._finish('Отменено пользователем')
                return
            generate_excel(table, out_path, title=query)
            self._finish(f'Готово: {out_path}')
        except GeminiClientError as e:
            self._finish(f'Ошибка API: {e}')
        except Exception as e:
            self._finish(f'Ошибка: {e}')

    def _finish(self, text):
        self.progress.stop()
        self.run_button.config(state='normal')
        self.status.config(text=text)
        messagebox.showinfo('Результат', text)

def run_app():
    root = tk.Tk()
    app = App(root)
    root.mainloop()
