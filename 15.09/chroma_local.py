import tkinter as tk
from tkinter import messagebox
import chromadb
from chromadb.utils import embedding_functions

# — ChromaDB —
print("🔹 Загружается модель...")
embedding_func = embedding_functions.SentenceTransformerEmbeddingFunction(
    model_name="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
)
client = chromadb.Client()
collection = client.create_collection(name="demo", embedding_function=embedding_func)

collection.add(
    documents=[
        "Python — это язык программирования, известный своей простотой и универсальностью.",
        "SQL используется для работы с реляционными базами данных.",
        "Велосипед — это средство передвижения, которое приводится в движение мышечной силой человека.",
        "Самое высокое здание в мире — Бурдж-Халифа в Дубае."
    ],
    metadatas=[
        {"source": "wiki", "topic": "programming"},
        {"source": "textbook", "topic": "database"},
        {"source": "encyclopedia", "topic": "transport"},
        {"source": "web", "topic": "architecture"},
    ],
    ids=["1", "2", "3", "4"]
)

# — Поиск —
def search():
    query = entry.get().strip()
    if not query:
        messagebox.showwarning("Предупреждение", "Введите запрос!")
        return
    
    for widget in results_frame.winfo_children():
        widget.destroy()

    try:
        results = collection.query(query_texts=[query], n_results=3)

        for doc, dist, meta in zip(results["documents"][0], results["distances"][0], results["metadatas"][0]):
            card = tk.Frame(results_frame, bg="#0b1e3d", bd=0, padx=20, pady=15)
            card.pack(fill="x", pady=10, padx=15)

            tk.Label(card, text=f"{meta['topic'].upper()}  •  dist={dist:.3f}",
                     font=("Arial", 11, "bold"),
                     bg="#0b1e3d", fg="#00ffff").pack(anchor="w")

            tk.Label(card, text=doc, font=("Arial", 12),
                     bg="#0b1e3d", fg="#ffffff", wraplength=650, justify="left").pack(anchor="w", pady=6)

            tk.Label(card, text=f"Источник: {meta['source']}",
                     font=("Arial", 10, "italic"),
                     bg="#0b1e3d", fg="#00ffff").pack(anchor="e")

    except Exception as e:
        messagebox.showerror("Ошибка", f"{e}")

# — UI —
root = tk.Tk()
root.title("Dynamic Document Search")
root.geometry("750x580")
root.configure(bg="#081b2e")
root.resizable(False, False)

# Заголовок
tk.Label(root, text="Dynamic Document Search", font=("Arial", 22, "bold"),
         fg="#00ffff", bg="#081b2e").pack(pady=(20, 10))

# Поле ввода крупное, кнопка сверху
entry = tk.Entry(root, font=("Arial", 16), width=60,
                 bg="#123456", fg="#ffffff", insertbackground="#00ffff",
                 bd=0, relief="flat")
entry.pack(pady=(0, 15), ipady=10)

search_btn = tk.Button(root, text="🔎 Поиск", command=search,
                       font=("Arial", 14, "bold"),
                       bg="#00ffff", fg="#081b2e", bd=0, padx=20, pady=8,
                       activebackground="#00bcd4", activeforeground="#081b2e")
search_btn.pack(pady=(0, 20))

# Результаты в Canvas для скролла
results_frame_container = tk.Frame(root, bg="#081b2e")
results_frame_container.pack(fill="both", expand=True, padx=10, pady=5)

canvas = tk.Canvas(results_frame_container, bg="#081b2e", highlightthickness=0)
scrollbar = tk.Scrollbar(results_frame_container, orient="vertical", command=canvas.yview)
canvas.configure(yscrollcommand=scrollbar.set)

canvas.pack(side="left", fill="both", expand=True)
scrollbar.pack(side="right", fill="y")

results_frame = tk.Frame(canvas, bg="#081b2e")
canvas.create_window((0, 0), window=results_frame, anchor="nw")

def on_frame_configure(event):
    canvas.configure(scrollregion=canvas.bbox("all"))

results_frame.bind("<Configure>", on_frame_configure)

root.mainloop()
