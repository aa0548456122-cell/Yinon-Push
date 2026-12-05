import json
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
from urllib.request import Request, urlopen
from io import BytesIO

from PIL import Image, ImageTk

APP = "Yinon Push"
ROOT = Path(__file__).resolve().parent
FEED = ROOT.parent / "service" / "data" / "feed.json"


class App:
    def __init__(self, root):
        self.root = root
        root.title(APP)
        root.geometry("900x700")
        root.minsize(600, 480)
        top = ttk.Frame(root, padding=12)
        top.pack(fill="x")
        ttk.Label(top, text="ינון פוש", font=("Arial", 21, "bold")).pack(side="right")
        ttk.Button(top, text="רענן", command=self.load).pack(side="left")
        self.status = tk.StringVar(value="ממתין לנתונים")
        ttk.Label(root, textvariable=self.status, anchor="e").pack(fill="x", padx=12)
        body = ttk.Panedwindow(root, orient="horizontal")
        body.pack(fill="both", expand=True, padx=12, pady=10)
        left = ttk.Frame(body)
        right = ttk.Frame(body)
        body.add(left, weight=1)
        body.add(right, weight=2)
        self.list = tk.Listbox(left, font=("Arial", 12), justify="right")
        self.list.pack(fill="both", expand=True)
        self.details = tk.Text(right, height=10, wrap="word", font=("Arial", 12))
        self.details.pack(fill="x")
        self.image_label = ttk.Label(right, text="בחר פרסום כדי לראות תמונה", anchor="center")
        self.image_label.pack(fill="both", expand=True, pady=8)
        self.list.bind("<<ListboxSelect>>", self.show)
        self.posts = []
        self.photo = None
        self.load()

    def load(self):
        try:
            self.posts = json.loads(FEED.read_text(encoding="utf-8")) if FEED.exists() else []
            self.list.delete(0, "end")
            for post in reversed(self.posts):
                title = (post.get("text") or "📷 פרסום עם תמונה")[:110].replace("\n", " ")
                self.list.insert("end", title)
            self.status.set(f"נטענו {len(self.posts)} פרסומים | ערוץ @yinonews")
        except Exception as exc:
            self.status.set("שגיאה בטעינת הנתונים")
            messagebox.showerror(APP, str(exc))

    def show(self, event=None):
        selection = self.list.curselection()
        if not selection:
            return
        post = list(reversed(self.posts))[selection[0]]
        self.details.delete("1.0", "end")
        self.details.insert("end", post.get("text", "") or "פרסום תמונה")
        if post.get("url"):
            self.details.insert("end", "\n\nקישור לפרסום: " + post["url"])
        self.image_label.configure(image="", text="טוען תמונה..." if post.get("images") else "אין תמונה בפרסום")
        self.photo = None
        if post.get("images"):
            threading.Thread(target=self.load_image, args=(post["images"][0],), daemon=True).start()

    def load_image(self, url):
        try:
            request = Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urlopen(request, timeout=30) as response:
                raw = response.read()
            image = Image.open(BytesIO(raw))
            image.thumbnail((620, 420))
            photo = ImageTk.PhotoImage(image.copy())
            self.root.after(0, lambda: self.display_image(photo))
        except Exception as exc:
            self.root.after(0, lambda: self.image_label.configure(text=f"טעינת התמונה נכשלה: {exc}", image=""))

    def display_image(self, photo):
        self.photo = photo
        self.image_label.configure(image=photo, text="")


if __name__ == "__main__":
    window = tk.Tk()
    App(window)
    window.mainloop()
