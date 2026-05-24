from __future__ import annotations

import re
import tempfile
from pathlib import Path
from urllib.parse import urlparse

from src.extractors.base import BaseExtractor, DownloadInfo, ExtractorError


class MegaExtractor(BaseExtractor):
    name = "mega"

    def can_handle(self, url: str) -> bool:
        host = urlparse(url).netloc.lower()
        return "mega.nz" in host or "mega.co.nz" in host

    def extract(self, url: str, config: dict) -> DownloadInfo:
        if "/folder/" in url:
            raise ExtractorError("لینک پوشه Mega پشتیبانی نمی‌شود — لینک فایل بدهید.")

        if "/file/" not in url:
            raise ExtractorError("فرمت لینک Mega نامعتبر است.")

        if "#" not in url:
            raise ExtractorError("کلید فایل Mega در URL لازم است (بعد از #).")

        file_id_match = re.search(r"/file/([^#/?]+)", url)
        file_id = file_id_match.group(1) if file_id_match else "file"

        filename = f"mega_{file_id}"
        size = None

        try:
            from mega import Mega

            mega = Mega()
            if hasattr(mega, "get_public_file_info"):
                info = mega.get_public_file_info(url)
                if info:
                    filename = info.get("name") or filename
                    size = info.get("size")
        except Exception:
            pass

        temp_dir = Path(tempfile.gettempdir()) / "DriveLinkUploader" / "mega"
        temp_dir.mkdir(parents=True, exist_ok=True)

        return DownloadInfo(
            url=url,
            filename=filename,
            size=int(size) if size else None,
            headers={"User-Agent": config["download"]["user_agent"]},
            requires_temp_file=True,
            temp_file_path=str(temp_dir / filename),
        )


def download_mega_to_temp(url: str, dest_path: Path, config: dict, progress_callback=None) -> Path:
    try:
        from mega import Mega
    except ImportError as exc:
        raise ExtractorError("کتابخانه mega.py نصب نیست.") from exc

    dest_path.parent.mkdir(parents=True, exist_ok=True)
    mega = Mega()

    def _progress(current: int, total: int):
        if progress_callback and total:
            progress_callback(current, total)

    saved = mega.download_url(url, str(dest_path.parent), progress_func=_progress)
    if saved:
        saved_path = Path(saved)
        if saved_path.exists():
            return saved_path

    if dest_path.exists():
        return dest_path

    candidates = sorted(dest_path.parent.glob("*"), key=lambda p: p.stat().st_mtime, reverse=True)
    if candidates:
        return candidates[0]

    raise ExtractorError("دانلود Mega ناموفق بود.")
