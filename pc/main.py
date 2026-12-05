import html
import json
import re
import threading
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
from urllib.request import Request, urlopen
from io import BytesIO
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from PIL import Image, ImageTk
import socket
import ctypes
import base64

BT_UUID = "b3a7c2d4-5e6f-4a1b-9c8d-7e6f5a4b3c21"

class GUID(ctypes.Structure):
    _fields_ = [("Data1", ctypes.c_uint32), ("Data2", ctypes.c_uint16), ("Data3", ctypes.c_uint16), ("Data4", ctypes.c_ubyte * 8)]

class SOCKADDR_BTH(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("addressFamily", ctypes.c_ushort), ("btAddr", ctypes.c_uint64), ("serviceClassId", GUID), ("port", ctypes.c_uint32)]

def connect_bluetooth(mac):
    parts = mac.replace("-", ":").split(":")
    if len(parts) != 6:
        raise ValueError("הזן כתובת Bluetooth בפורמט 00:11:22:33:44:55")
    address = int("".join(parts), 16)
    a, b, c, d = BT_UUID.split("-")
    guid = GUID(int(a, 16), int(b, 16), int(c, 16), (ctypes.c_ubyte * 8)(*bytes.fromhex(d)))
    addr = SOCKADDR_BTH(32, address, guid, 0)
    sock = socket.socket(32, socket.SOCK_STREAM, 3)
    ws = ctypes.WinDLL("Ws2_32.dll", use_last_error=True)
    fn = ws.WSAConnect
    fn.argtypes = [ctypes.c_size_t, ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
    fn.restype = ctypes.c_int
    if fn(sock.fileno(), ctypes.byref(addr), ctypes.sizeof(addr), None, None, None, None) != 0:
        error = ws.WSAGetLastError()
        sock.close()
        raise OSError(error, "חיבור Bluetooth נכשל")
    return sock


APP = "Yinon Push"
CHANNEL_URL = "https://t.me/s/yinonews"
ROOT = Path(__file__).resolve().parent
FEED = Path.home() / "AppData" / "Local" / "YinonPush" / "feed.json"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
IMAGE_RE = re.compile(r"""url\((?:['"])?(.*?)(?:['"])?\)""", re.I)


def collect_posts():
    # Telegram's public preview is paginated. Walk backwards until 72 hours ago.
    cutoff_ms = int((datetime.now().astimezone().timestamp() - 3 * 24 * 60 * 60) * 1000)
    posts, seen = [], set()
    before = None
    for page_number in range(40):  # safety limit: at most 40 preview pages
        page_url = CHANNEL_URL if before is None else f"{CHANNEL_URL}?before={before}"
        response = requests.get(page_url, headers=HEADERS, timeout=(10, 40))
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        nodes = soup.select(".tgme_widget_message_wrap")
        if not nodes:
            break
        page_oldest_id = None
        page_oldest_ms = None
        for node in nodes:
            link = node.select_one(".tgme_widget_message_date")
            href = link.get("href", "") if link else ""
            post_id = href.rstrip("/").split("/")[-1] if href else ""
            if post_id:
                try:
                    numeric_id = int(post_id)
                    if page_oldest_id is None or numeric_id < page_oldest_id:
                        page_oldest_id = numeric_id
                except ValueError:
                    pass
            date = node.select_one("time[datetime]")
            date_text = date.get("datetime", "") if date else ""
            try:
                timestamp = int(datetime.fromisoformat(date_text.replace("Z", "+00:00")).timestamp() * 1000)
            except Exception:
                timestamp = 0
            if timestamp:
                page_oldest_ms = timestamp if page_oldest_ms is None else min(page_oldest_ms, timestamp)
            if not post_id or post_id in seen or (timestamp and timestamp < cutoff_ms):
                continue
            body = node.select_one(".tgme_widget_message_text")
            text = html.unescape(body.get_text("\n", strip=True)) if body else ""
            images = []
            for photo in node.select(".tgme_widget_message_photo_wrap"):
                match = IMAGE_RE.search(photo.get("style", ""))
                if match:
                    url = urljoin(CHANNEL_URL, match.group(1).strip().strip(chr(39)).strip(chr(34)))
                    if url.startswith("https://") and url not in images:
                        images.append(url)
            if text or images:
                posts.append({"id": post_id, "src": "yinonews", "title": "", "text": text,
                              "img": images[0] if images else "", "images": images,
                              "time": timestamp, "date": date_text, "url": href})
            seen.add(post_id)
        if page_oldest_ms is not None and page_oldest_ms < cutoff_ms:
            break
        if page_oldest_id is None or (before is not None and page_oldest_id >= before):
            break
        before = page_oldest_id
    posts.sort(key=lambda item: item.get("date", ""))
    FEED.parent.mkdir(parents=True, exist_ok=True)
    temp = FEED.with_suffix(".tmp")
    temp.write_text(json.dumps(posts, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(FEED)
    return posts


class App:
    def __init__(self, root):
        self.root = root
        root.title(APP)
        root.geometry("900x700")
        root.minsize(600, 480)
        top = ttk.Frame(root, padding=12)
        top.pack(fill="x")
        ttk.Label(top, text="ינון פוש", font=("Arial", 21, "bold")).pack(side="right")
        ttk.Button(top, text="רענן מהערוץ", command=self.refresh).pack(side="left")
        self.mac = tk.StringVar()
        ttk.Entry(top, textvariable=self.mac, width=18).pack(side="left", padx=6)
        ttk.Button(top, text="התחבר לטלפון", command=self.connect_phone).pack(side="left")
        self.status = tk.StringVar(value="מתחבר לתצוגה הציבורית של הערוץ...")
        ttk.Label(root, textvariable=self.status, anchor="e").pack(fill="x", padx=12)
        body = ttk.Panedwindow(root, orient="horizontal")
        body.pack(fill="both", expand=True, padx=12, pady=10)
        left, right = ttk.Frame(body), ttk.Frame(body)
        body.add(left, weight=1)
        body.add(right, weight=2)
        self.list = tk.Listbox(left, font=("Arial", 12), justify="right")
        self.list.pack(fill="both", expand=True)
        self.details = tk.Text(right, height=10, wrap="word", font=("Arial", 12))
        self.details.pack(fill="x")
        self.image_label = ttk.Label(right, text="בחר פרסום כדי לראות תמונה", anchor="center")
        self.image_label.pack(fill="both", expand=True, pady=8)
        self.list.bind("<<ListboxSelect>>", self.show)
        self.posts, self.photo = [], None
        self.bt_socket = None
        self.sent_ids = set()
        self.load()
        self.refresh()

    def connect_phone(self):
        mac = self.mac.get().strip()
        self.status.set("מתחבר לטלפון דרך Bluetooth...")
        threading.Thread(target=self._connect_worker, args=(mac,), daemon=True).start()

    def _recv_line(self, sock, limit=65536):
        data = bytearray()
        while len(data) < limit:
            chunk = sock.recv(1)
            if not chunk:
                raise ConnectionError("הטלפון סגר את החיבור")
            if chunk == b"\n":
                return data.decode("utf-8").strip()
            if chunk != b"\\r":
                data.extend(chunk)
        raise ValueError("הודעת Bluetooth ארוכה מדי")

    def _connect_worker(self, mac):
        try:
            sock = connect_bluetooth(mac)
            sock.settimeout(180.0)
            # Android sends its configuration immediately after accepting RFCOMM.
            first_line = self._recv_line(sock)
            config = json.loads(first_line)
            if config.get("t") != "config":
                raise ConnectionError("הטלפון לא שלח הודעת הגדרות תקינה")
            if not config.get("yinonews", False):
                raise ConnectionError("ערוץ ינון ניוז אינו מאופשר בטלפון")
            self.bt_socket = sock
            self.root.after(0, lambda: self.status.set("הטלפון אישר חיבור; שולח פרסומים ותמונות..."))
            self.send_pending()
            sock.settimeout(180.0)
        except Exception as exc:
            try:
                sock.close()
            except Exception:
                pass
            self.root.after(0, lambda err=str(exc): self.status.set(f"שגיאת Bluetooth: {err}"))

    def send_pending(self):
        sock = self.bt_socket
        if not sock:
            return
        try:
            for post in self.posts:
                pid = str(post.get("id", ""))
                if not pid or pid in self.sent_ids:
                    continue
                payload = {"t": "item", **post}
                image_urls = post.get("images") or ([post.get("img")] if post.get("img") else [])
                if image_urls:
                    try:
                        response = requests.get(image_urls[0], headers=HEADERS, timeout=(15, 300))
                        response.raise_for_status()
                        raw = response.content
                        if len(raw) <= 4 * 1024 * 1024:
                            payload["image_data"] = base64.b64encode(raw).decode("ascii")
                    except Exception:
                        pass
                sock.sendall((json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8"))
                self.sent_ids.add(pid)
            self.root.after(0, lambda: self.status.set(f"נשלחו {len(self.sent_ids)} פרסומים דרך Bluetooth"))
        except Exception as exc:
            try:
                sock.close()
            except Exception:
                pass
            self.bt_socket = None
            self.root.after(0, lambda: self.status.set(f"החיבור נותק: {exc}"))

    def load(self):
        try:
            self.posts = json.loads(FEED.read_text(encoding="utf-8")) if FEED.exists() else []
            self.list.delete(0, "end")
            for post in reversed(self.posts):
                title = (post.get("text") or "📷 פרסום עם תמונה")[:110].replace("\\n", " ")
                self.list.insert("end", title)
            self.status.set(f"נטענו {len(self.posts)} פרסומים | @yinonews")
        except Exception as exc:
            self.status.set(f"שגיאה בטעינת נתונים: {exc}")

    def refresh(self):
        self.status.set("מוריד פרסומים חדשים מ־@yinonews...")
        threading.Thread(target=self._refresh_worker, daemon=True).start()

    def _refresh_worker(self):
        try:
            posts = collect_posts()
            self.root.after(0, lambda: self._refresh_done(posts))
        except Exception as exc:
            self.root.after(0, lambda: self.status.set(f"לא ניתן להתחבר לערוץ: {exc}"))

    def _refresh_done(self, posts):
        self.posts = posts
        self.list.delete(0, "end")
        for post in reversed(posts):
            self.list.insert("end", (post.get("text") or "📷 פרסום עם תמונה")[:110].replace("\\n", " "))
        self.status.set(f"עודכנו {len(posts)} פרסומים | @yinonews")
        self.send_pending()

    def show(self, event=None):
        selection = self.list.curselection()
        if not selection:
            return
        post = list(reversed(self.posts))[selection[0]]
        self.details.delete("1.0", "end")
        self.details.insert("end", post.get("text", "") or "פרסום תמונה")
        if post.get("url"):
            self.details.insert("end", "\\n\\nקישור לפרסום: " + post["url"])
        self.image_label.configure(image="", text="טוען תמונה..." if post.get("images") else "אין תמונה בפרסום")
        self.photo = None
        if post.get("images"):
            threading.Thread(target=self.load_image, args=(post["images"][0],), daemon=True).start()

    def load_image(self, url):
        try:
            request = Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urlopen(request, timeout=300) as response:
                raw = response.read()
            image = Image.open(BytesIO(raw))
            image.thumbnail((620, 420))
            preview = image.copy()
            self.root.after(0, lambda: self.display_image(preview))
        except Exception as exc:
            self.root.after(0, lambda: self.image_label.configure(text=f"טעינת התמונה נכשלה: {exc}", image=""))

    def display_image(self, image):
        photo = ImageTk.PhotoImage(image)
        self.photo = photo
        self.image_label.configure(image=photo, text="")


if __name__ == "__main__":
    window = tk.Tk()
    App(window)
    window.mainloop()
