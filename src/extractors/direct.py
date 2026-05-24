from __future__ import annotations

import re
from urllib.parse import unquote, urlparse

import httpx

from src.extractors.base import BaseExtractor, DownloadInfo, ExtractorError

DIRECT_EXTENSIONS = {
    ".zip", ".rar", ".7z", ".tar", ".gz", ".bz2",
    ".mp4", ".mkv", ".avi", ".mov", ".webm", ".mp3", ".m4a", ".wav",
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
    ".jpg", ".jpeg", ".png", ".gif", ".webp",
    ".exe", ".msi", ".dmg", ".apk", ".iso",
}


def _filename_from_content_disposition(header: str | None) -> str | None:
    if not header:
        return None
    match = re.search(r'filename\*?=(?:UTF-8\'\')?"?([^";]+)"?', header, re.I)
    if match:
        return unquote(match.group(1).strip())
    return None


def _filename_from_url(url: str) -> str:
    path = urlparse(url).path
    name = unquote(path.rsplit("/", 1)[-1])
    if name and "." in name:
        return name
    return "download.bin"


class DirectExtractor(BaseExtractor):
    name = "direct"

    def can_handle(self, url: str) -> bool:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https"):
            return False
        host = (parsed.netloc or "").lower()
        if any(x in host for x in ("youtube.com", "youtu.be", "mediafire.com", "mega.nz", "mega.co.nz")):
            return False
        path_lower = parsed.path.lower()
        if any(path_lower.endswith(ext) for ext in DIRECT_EXTENSIONS):
            return True
        if "/download" in path_lower or "/file/" in path_lower:
            return True
        return True

    def extract(self, url: str, config: dict) -> DownloadInfo:
        headers = {"User-Agent": config["download"]["user_agent"]}
        timeout = config["download"]["timeout_seconds"]

        try:
            with httpx.Client(follow_redirects=True, timeout=timeout) as client:
                response = client.head(url, headers=headers)
                if response.status_code >= 400:
                    response = client.get(url, headers=headers)
                    response.close()

                content_type = response.headers.get("content-type", "")
                if "text/html" in content_type and response.status_code == 200:
                    raise ExtractorError(
                        "لینک مستقیم نیست — صفحه HTML برگشت. extractor دیگری امتحان کنید."
                    )

                filename = (
                    _filename_from_content_disposition(response.headers.get("content-disposition"))
                    or _filename_from_url(str(response.url))
                )
                size_header = response.headers.get("content-length")
                size = int(size_header) if size_header and size_header.isdigit() else None

                return DownloadInfo(
                    url=str(response.url),
                    filename=filename,
                    size=size,
                    headers=headers,
                )
        except ExtractorError:
            raise
        except httpx.HTTPError as exc:
            raise ExtractorError(f"خطا در بررسی لینک مستقیم: {exc}") from exc
