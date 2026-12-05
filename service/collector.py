#!/usr/bin/env python3
"""Collect text and photo posts from Telegram's public web preview."""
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
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
IMAGE_RE = re.compile(r"""url\((?:['"])?(.*?)(?:['"])?\)""", re.I)


def clean_text(value):
    value = html.unescape(value or "")
    return re.sub(r"\n{3,}", "\n\n", value).strip()


def collect():
    response = requests.get(CHANNEL_URL, headers=HEADERS, timeout=(10, 40))
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    posts, seen = [], set()
    for node in soup.select(".tgme_widget_message_wrap"):
        link = node.select_one(".tgme_widget_message_date")
        post_id = link.get("href", "").rstrip("/").split("/")[-1] if link else ""
        if post_id and post_id in seen:
            continue
        body = node.select_one(".tgme_widget_message_text")
        text = clean_text(body.get_text("\n", strip=True)) if body else ""
        images = []
        for photo in node.select(".tgme_widget_message_photo_wrap"):
            style = photo.get("style", "")
            match = IMAGE_RE.search(style)
            if match:
                image_url = urljoin(CHANNEL_URL, match.group(1).strip().strip("'\\""))
                if image_url.startswith("https://") and image_url not in images:
                    images.append(image_url)
        # Keep photo-only posts too; ignore video/audio/document-only messages.
        if not text and not images:
            continue
        date = node.select_one("time[datetime]")
        posts.append({
            "id": post_id,
            "text": text,
            "images": images,
            "date": date.get("datetime", "") if date else "",
            "url": link.get("href", "") if link else ""
        })
        if post_id:
            seen.add(post_id)
    posts.sort(key=lambda item: item.get("date", ""))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(posts, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(OUT)
    return len(posts)


if __name__ == "__main__":
    while True:
        try:
            print("Collected", collect(), "text/photo posts", flush=True)
        except Exception as exc:
            print("Collection failed:", repr(exc), flush=True)
        time.sleep(60)
