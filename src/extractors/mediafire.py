from __future__ import annotations

import re
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

from src.extractors.base import BaseExtractor, DownloadInfo, ExtractorError


class MediaFireExtractor(BaseExtractor):
    name = "mediafire"

    def can_handle(self, url: str) -> bool:
        host = urlparse(url).netloc.lower()
        return "mediafire.com" in host

    def extract(self, url: str, config: dict) -> DownloadInfo:
        headers = {"User-Agent": config["download"]["user_agent"]}
        timeout = config["download"]["timeout_seconds"]

        try:
            with httpx.Client(follow_redirects=True, timeout=timeout) as client:
                response = client.get(url, headers=headers)
                response.raise_for_status()
                html = response.text
        except httpx.HTTPError as exc:
            raise ExtractorError(f"خطا در دریافت صفحه MediaFire: {exc}") from exc

        soup = BeautifulSoup(html, "html.parser")

        download_url = None
        download_btn = soup.select_one("#downloadButton")
        if download_btn and download_btn.get("href"):
            download_url = download_btn["href"]

        if not download_url:
            match = re.search(r'href="(https://download\d+\.mediafire\.com/[^"]+)"', html)
            if match:
                download_url = match.group(1)

        if not download_url:
            raise ExtractorError("لینک دانلود MediaFire یافت نشد.")

        filename = "mediafire_download"
        label = soup.select_one(".dl-btn-label")
        if label:
            filename = label.get_text(strip=True)
        else:
            title = soup.select_one(".filename")
            if title:
                filename = title.get_text(strip=True)

        size = None
        size_el = soup.select_one(".details li")
        if size_el:
            size_text = size_el.get_text(strip=True)
            size = _parse_size(size_text)

        return DownloadInfo(
            url=download_url,
            filename=filename,
            size=size,
            headers=headers,
        )


def _parse_size(text: str) -> int | None:
    text = text.strip().upper()
    units = {"B": 1, "KB": 1024, "MB": 1024**2, "GB": 1024**3}
    match = re.match(r"([\d.]+)\s*([KMG]?B)", text)
    if not match:
        return None
    value = float(match.group(1))
    unit = match.group(2)
    return int(value * units.get(unit, 1))
