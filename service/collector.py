#!/usr/bin/env python3
"""Yinon Push public-channel collector. Text and image posts only."""
import html
import json
import re
import time
from pathlib import Path
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

CHANNEL_URL = "https://t.me/s/yinonews"
OUT = Path(__file__).resolve().parent / "data" / "feed.json"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; YinonPush/0.1)"}

def clean_text(value):
    value = html.unescape(value or "")
    return re.sub(r"\n{3,}", "\n\n", value).strip()

def collect():
    response = requests.get(CHANNEL_URL, headers=HEADERS, timeout=30)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    posts = []
    for node in soup.select(".tgme_widget_message_wrap"):
        body = node.select_one(".tgme_widget_message_text")
        if body is None:
            continue
        text = clean_text(body.get_text("\n", strip=True))
        images = []
        for photo in node.select(".tgme_widget_message_photo_wrap"):
            style = photo.get("style", "")
            match = re.search(r"""background-image:\s*url\(['"]?(.*?)['"]?\)""", style)
            if match:
                images.append(urljoin(CHANNEL_URL, match.group(1)))
        if not text and not images:
            continue
        date = node.select_one("time[datetime]")
        link = node.select_one(".tgme_widget_message_date")
        posts.append({
            "id": (link.get("href", "").rstrip("/").split("/")[-1] if link else ""),
            "text": text,
            "images": images,
            "date": date.get("datetime", "") if date else ""
        })
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(posts, ensure_ascii=False, indent=2), encoding="utf-8")
    return len(posts)

if __name__ == "__main__":
    while True:
        try:
            print("Collected", collect(), "posts", flush=True)
        except Exception as exc:
            print("Collection failed:", exc, flush=True)
        time.sleep(60)
