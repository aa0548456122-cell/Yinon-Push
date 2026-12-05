import json, os, threading, tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
from urllib.request import urlopen, Request

APP = "Yinon Push"
ROOT = Path(__file__).resolve().parent
FEED = ROOT.parent / "service" / "data" / "feed.json"

class App:
    def __init__(self, root):
        self.root=root
        root.title(APP); root.geometry("760x620"); root.minsize(520,420)
        top=ttk.Frame(root,padding=12); top.pack(fill="x")
        ttk.Label(top,text="ינון פוש",font=("Arial",20,"bold")).pack(side="right")
        ttk.Button(top,text="רענן",command=self.load).pack(side="left")
        self.status=tk.StringVar(value="ממתין לנתונים")
        ttk.Label(root,textvariable=self.status,anchor="e").pack(fill="x",padx=12)
        self.list=tk.Listbox(root,font=("Arial",12),justify="right")
        self.list.pack(fill="both",expand=True,padx=12,pady=8)
        self.details=tk.Text(root,height=8,wrap="word",font=("Arial",12))
        self.details.pack(fill="x",padx=12,pady=(0,12))
        self.list.bind("<<ListboxSelect>>",self.show)
        self.posts=[]
        self.load()
    def load(self):
        try:
            self.posts=json.loads(FEED.read_text(encoding="utf-8")) if FEED.exists() else []
            self.list.delete(0,"end")
            for p in reversed(self.posts):
                s=(p.get("text") or "תמונה")[:100].replace("\n"," ")
                self.list.insert("end",s)
            self.status.set(f"נטענו {len(self.posts)} פרסומים | מקור: ערוץ @yinonews")
        except Exception as e:
            self.status.set("שגיאה בטעינת הנתונים")
            messagebox.showerror(APP,str(e))
    def show(self,event=None):
        sel=self.list.curselection()
        if not sel:return
        p=list(reversed(self.posts))[sel[0]]
        self.details.delete("1.0","end")
        self.details.insert("end",p.get("text",""))
        if p.get("images"): self.details.insert("end","\n\nתמונות: "+" | ".join(p["images"]))
if __name__=="__main__":
    r=tk.Tk(); App(r); r.mainloop()
