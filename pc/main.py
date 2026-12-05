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
import ssl

BT_UUID = "b3a7c2d4-5e6f-4a1b-9c8d-7e6f5a4b3c21"

class GUID(ctypes.Structure):
    _fields_ = [("Data1", ctypes.c_uint32), ("Data2", ctypes.c_uint16), ("Data3", ctypes.c_uint16), ("Data4", ctypes.c_ubyte * 8)]

class SOCKADDR_BTH(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("addressFamily", ctypes.c_ushort), ("btAddr", ctypes.c_uint64), ("serviceClassId", GUID), ("port", ctypes.c_uint32)]

class BT_SEARCH_PARAMS(ctypes.Structure):
    _fields_ = [("dwSize", ctypes.c_int), ("fReturnAuthenticated", ctypes.c_int),
                ("fReturnRemembered", ctypes.c_int), ("fReturnUnknown", ctypes.c_int),
                ("fReturnConnected", ctypes.c_int), ("fIssueInquiry", ctypes.c_int),
                ("cTimeoutMultiplier", ctypes.c_ubyte), ("hRadio", ctypes.c_void_p)]

class SYSTEMTIME(ctypes.Structure):
    _fields_ = [("wYear", ctypes.c_ushort), ("wMonth", ctypes.c_ushort),
                ("wDayOfWeek", ctypes.c_ushort), ("wDay", ctypes.c_ushort),
                ("wHour", ctypes.c_ushort), ("wMinute", ctypes.c_ushort),
                ("wSecond", ctypes.c_ushort), ("wMilliseconds", ctypes.c_ushort)]

class BLUETOOTH_DEVICE_INFO(ctypes.Structure):
    _fields_ = [("dwSize", ctypes.c_int), ("Address", ctypes.c_uint64),
                ("ulClassofDevice", ctypes.c_uint32), ("fConnected", ctypes.c_int),
                ("fRemembered", ctypes.c_int), ("fAuthenticated", ctypes.c_int),
                ("stLastSeen", SYSTEMTIME), ("stLastUsed", SYSTEMTIME),
                ("szName", ctypes.c_wchar * 248)]

def paired_bluetooth_devices():
    api = ctypes.WinDLL("bthprops.cpl", use_last_error=True)
    first = api.BluetoothFindFirstDevice
    first.argtypes = [ctypes.POINTER(BT_SEARCH_PARAMS), ctypes.POINTER(BLUETOOTH_DEVICE_INFO)]
    first.restype = ctypes.c_void_p
    nxt = api.BluetoothFindNextDevice
    nxt.argtypes = [ctypes.c_void_p, ctypes.POINTER(BLUETOOTH_DEVICE_INFO)]
    nxt.restype = ctypes.c_int
    close = api.BluetoothFindDeviceClose
    close.argtypes = [ctypes.c_void_p]
    close.restype = ctypes.c_int
    params = BT_SEARCH_PARAMS()
    params.dwSize = ctypes.sizeof(params)
    params.fReturnAuthenticated = 1
    params.fReturnRemembered = 1
    params.fReturnConnected = 1
    info = BLUETOOTH_DEVICE_INFO()
    info.dwSize = ctypes.sizeof(info)
    handle = first(ctypes.byref(params), ctypes.byref(info))
    devices = []
    if not handle:
        return devices
    try:
        while True:
            address = info.Address
            mac = ":".join("%02X" % ((address >> shift) & 255) for shift in (40,32,24,16,8,0))
            name = info.szName.strip() or mac
            devices.append({"name": name, "mac": mac, "connected": bool(info.fConnected)})
            info = BLUETOOTH_DEVICE_INFO()
            info.dwSize = ctypes.sizeof(info)
            if not nxt(handle, ctypes.byref(info)):
                break
    finally:
        close(handle)
    return devices

def connect_bluetooth(mac):
    parts = mac.replace("-", ":").split(":")
    if len(parts) != 6:
        raise ValueError("הזן כתובת Bluetooth בפורמט 00:11:22:33:44:55")
    address = int("".join(parts), 16)
    a, b, c, d, e = BT_UUID.split("-")
    # A Bluetooth UUID has five canonical groups; Data4 is the final 16 hex digits.
    guid = GUID(int(a, 16), int(b, 16), int(c, 16), (ctypes.c_ubyte * 8)(*bytes.fromhex(d + e)))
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

def windows_ca_bundle():
    # Use Windows trusted roots so approved filtering certificates are recognized.
    if not hasattr(ssl, "enum_certificates"):
        return True
    cert_dir = Path.home() / "AppData" / "Local" / "YinonPush"
    cert_dir.mkdir(parents=True, exist_ok=True)
    bundle = cert_dir / "windows-root-ca.pem"
    try:
        pem_parts = []
        for cert_bytes, encoding, trust in ssl.enum_certificates("ROOT"):
            if encoding == "x509_asn":
                try:
                    pem_parts.append(ssl.DER_cert_to_PEM_cert(cert_bytes))
                except Exception:
                    pass
        if not pem_parts:
            return True
        content = "".join(pem_parts)
        if not bundle.exists() or bundle.read_text(encoding="ascii", errors="ignore") != content:
            bundle.write_text(content, encoding="ascii")
        return str(bundle)
    except Exception:
        return True


CA_BUNDLE = windows_ca_bundle()
IMAGE_RE = re.compile(r"""url\((?:['"])?(.*?)(?:['"])?\)""", re.I)


def _extract_image_urls(item):
    found = []
    for key in ("image", "img", "photo", "thumbnail", "image_url", "media_url"):
        value = item.get(key)
        if isinstance(value, str) and value.startswith("http"):
            found.append(value)
    for key in ("images", "photos", "media", "attachments", "enclosures"):
        values = item.get(key) or []
        if isinstance(values, dict):
            values = [values]
        if isinstance(values, list):
            for value in values:
                if isinstance(value, str) and value.startswith("http"):
                    found.append(value)
                elif isinstance(value, dict):
                    for field in ("url", "src", "href", "image", "media_url"):
                        url = value.get(field)
                        if isinstance(url, str) and url.startswith("http"):
                            found.append(url)
    html_text = " ".join(str(item.get(k, "")) for k in ("content", "description", "content_html"))
    found.extend(re.findall(r"""<img[^>]+src=[\"']([^\"']+)""", html_text, re.I))
    return list(dict.fromkeys(u for u in found if u.startswith("https://")))


def _normalise_json_feed(data):
    # Telegram native JSON: embedded JPEG previews live in photo.sizes[].inflated.bytes.
    if isinstance(data, list):
        items = data
    elif isinstance(data, dict):
        items = data.get("items") or data.get("posts") or data.get("messages") or data.get("results") or []
    else:
        items = []
    posts = []
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        media = item.get("media") or {}
        image_data = ""
        images = []
        if isinstance(media, dict) and media.get("_") == "messageMediaPhoto":
            photo = media.get("photo") or {}
            candidates = []
            for size in photo.get("sizes") or []:
                inflated = size.get("inflated") or {} if isinstance(size, dict) else {}
                encoded = inflated.get("bytes", "") if isinstance(inflated, dict) else ""
                if encoded:
                    try:
                        raw = base64.b64decode(encoded)
                        if raw.startswith(b"\\xff\\xd8\\xff") or raw.startswith(b"\\x89PNG\\r\\n\\x1a\\n"):
                            candidates.append(raw)
                    except Exception:
                        pass
            if candidates:
                image_data = base64.b64encode(max(candidates, key=len)).decode("ascii")
        text_value = item.get("message") or item.get("text") or item.get("content_text") or item.get("content") or item.get("description") or item.get("title") or ""
        text_value = BeautifulSoup(str(text_value), "html.parser").get_text("\\n", strip=True)
        if not image_data:
            images = _extract_image_urls(item)
        raw_id = item.get("id") or item.get("guid") or item.get("link") or item.get("url") or str(index)
        date_value = item.get("date") or item.get("published") or item.get("pubDate") or item.get("created_at") or ""
        try:
            stamp = int(float(date_value) * 1000) if isinstance(date_value, (int, float)) or str(date_value).isdigit() else int(datetime.fromisoformat(str(date_value).replace("Z", "+00:00")).timestamp() * 1000)
        except Exception:
            stamp = 0
        if text_value or images or image_data:
            posts.append({"id": str(raw_id), "src": "yinonews", "title": "", "text": text_value,
                          "img": images[0] if images else "", "images": images, "image_data": image_data,
                          "time": stamp, "date": str(date_value),
                          "url": item.get("link") or item.get("url") or f"https://t.me/yinonews/{raw_id}"})
    posts.sort(key=lambda p: (p.get("time", 0), p.get("id", "")))
    return posts

def collect_posts():
    # Try independent public JSON feed providers first. If Rimon blocks them too,
    # fall back to Telegram's ordinary public preview.
    providers = [
        ("https://tg-rss.contractsguard.com/feed/yinonews", "JSON feed"),
        ("https://tg.i-c-a.su/json/yinonews?limit=100", "Telegram JSON mirror"),
    ]
    errors = []
    for feed_url, label in providers:
        try:
            response = requests.get(feed_url, headers=HEADERS, timeout=(12, 45), verify=CA_BUNDLE)
            response.raise_for_status()
            data = response.json()
            posts = _normalise_json_feed(data)
            if posts:
                break
            errors.append(f"{label}: לא נמצאו פרסומים בפורמט הצפוי")
        except Exception as exc:
            errors.append(f"{label}: {exc}")
    else:
        # Last resort: Telegram web preview, with the existing pagination logic.
        posts, seen = [], set()
        before = None
        cutoff_ms = int((datetime.now().astimezone().timestamp() - 3 * 24 * 60 * 60) * 1000)
        try:
            for page_number in range(40):
                page_url = CHANNEL_URL if before is None else f"{CHANNEL_URL}?before={before}"
                response = requests.get(page_url, headers=HEADERS, timeout=(10, 40), verify=CA_BUNDLE)
                response.raise_for_status()
                soup = BeautifulSoup(response.text, "html.parser")
                nodes = soup.select(".tgme_widget_message_wrap")
                if not nodes:
                    break
                page_oldest_id = None
                page_oldest_ms = None
                for node in nodes:
                    link_node = node.select_one(".tgme_widget_message_date")
                    href = link_node.get("href", "") if link_node else ""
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
                    post_text = html.unescape(body.get_text("\\n", strip=True)) if body else ""
                    images = []
                    for photo in node.select(".tgme_widget_message_photo_wrap"):
                        match = IMAGE_RE.search(photo.get("style", ""))
                        if match:
                            image_url = urljoin(CHANNEL_URL, match.group(1).strip().strip(chr(39)).strip(chr(34)))
                            if image_url.startswith("https://") and image_url not in images:
                                images.append(image_url)
                    if post_text or images:
                        posts.append({"id": post_id, "src": "yinonews", "title": "", "text": post_text,
                                      "img": images[0] if images else "", "images": images,
                                      "time": timestamp, "date": date_text, "url": href})
                    seen.add(post_id)
                if page_oldest_ms is not None and page_oldest_ms < cutoff_ms:
                    break
                if page_oldest_id is None or (before is not None and page_oldest_id >= before):
                    break
                before = page_oldest_id
        except Exception as exc:
            raise ConnectionError("כל מקורות הפרסומים נכשלו: " + " | ".join(errors) +
                                  " | Telegram: " + str(exc))
    FEED.parent.mkdir(parents=True, exist_ok=True)
    temp = FEED.with_suffix(".tmp")
    temp.write_text(json.dumps(posts, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(FEED)
    return posts


class App:
    def __init__(self, root):
        self.root = root
        root.title(APP)
        root.geometry("1040x720")
        root.minsize(720, 520)
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure("Header.TFrame", background="#14243a")
        style.configure("Title.TLabel", background="#14243a", foreground="white", font=("Arial", 22, "bold"))
        style.configure("Status.TLabel", background="#eef2f7", foreground="#26364a", font=("Arial", 10))
        header = ttk.Frame(root, style="Header.TFrame", padding=14)
        header.pack(fill="x")
        ttk.Label(header, text="ינון פוש", style="Title.TLabel").pack(side="right")
        controls = ttk.Frame(root, padding=(12, 10))
        controls.pack(fill="x")
        ttk.Button(controls, text="רענן מהערוץ", command=self.refresh).pack(side="left", padx=4)
        ttk.Label(controls, text="טלפון Bluetooth:").pack(side="right", padx=6)
        self.device_var = tk.StringVar()
        self.device_map = {}
        self.device_box = ttk.Combobox(controls, textvariable=self.device_var, state="readonly", width=32)
        self.device_box.pack(side="right", padx=4)
        ttk.Button(controls, text="רענן מכשירים", command=self.refresh_devices).pack(side="right", padx=4)
        ttk.Button(controls, text="התחבר", command=self.connect_phone).pack(side="right", padx=4)
        self.status = tk.StringVar(value="מאתר טלפונים מצומדים ומתחבר לתצוגת הערוץ...")
        ttk.Label(root, textvariable=self.status, style="Status.TLabel", anchor="e", padding=8).pack(fill="x", padx=12)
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
        self.refresh_devices()
        self.refresh()

    def refresh_devices(self):
        self.status.set("מחפש טלפונים שכבר הותאמו למחשב...")
        threading.Thread(target=self._devices_worker, daemon=True).start()

    def _devices_worker(self):
        try:
            devices = paired_bluetooth_devices()
            self.root.after(0, lambda d=devices: self._devices_done(d))
        except Exception as exc:
            self.root.after(0, lambda e=str(exc): self.status.set(f"שגיאה באיתור Bluetooth: {e}"))

    def _devices_done(self, devices):
        self.device_map = {}
        labels = []
        for d in devices:
            label = d["name"] + (" · מחובר" if d["connected"] else "")
            if label in self.device_map:
                label += " (" + d["mac"][-5:] + ")"
            self.device_map[label] = d["mac"]
            labels.append(label)
        self.device_box["values"] = labels
        if labels:
            self.device_box.current(0)
            self.status.set(f"נמצאו {len(labels)} מכשירים מצומדים. בחר את הטלפון ולחץ התחבר.")
        else:
            self.device_var.set("")
            self.status.set("לא נמצאו טלפונים מצומדים. יש לצמד את הטלפון בהגדרות Bluetooth של Windows ואז לרענן.")

    def connect_phone(self):
        mac = self.device_map.get(self.device_var.get(), "")
        if not mac:
            self.status.set("בחר טלפון מהרשימה. אם הרשימה ריקה, צמד אותו תחילה ב-Windows.")
            return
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
                        response = requests.get(image_urls[0], headers=HEADERS, timeout=(15, 300), verify=CA_BUNDLE)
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
        if post.get("image_data"):
            threading.Thread(target=self.load_embedded_image, args=(post["image_data"],), daemon=True).start()
        elif post.get("images"):
            threading.Thread(target=self.load_image, args=(post["images"][0],), daemon=True).start()

    def load_embedded_image(self, encoded):
        # Decode Telegram JSON preview bytes locally; Android stores the same image_data offline.
        try:
            raw = base64.b64decode(encoded)
            image = Image.open(BytesIO(raw))
            image.thumbnail((620, 420))
            self.root.after(0, lambda: self.display_image(image.copy()))
        except Exception as exc:
            self.root.after(0, lambda: self.image_label.configure(text=f"טעינת התמונה נכשלה: {exc}", image=""))

    def load_image(self, url):
        try:
            response = requests.get(url, headers=HEADERS, timeout=(15, 300), verify=CA_BUNDLE)
            response.raise_for_status()
            raw = response.content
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
