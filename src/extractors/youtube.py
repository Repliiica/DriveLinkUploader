from __future__ import annotations

import re
import tempfile
from pathlib import Path
from urllib.parse import urlparse

from src.extractors.base import BaseExtractor, DownloadInfo, ExtractorError


class YouTubeExtractor(BaseExtractor):
    name = "youtube"

    def can_handle(self, url: str) -> bool:
        host = urlparse(url).netloc.lower()
        return "youtube.com" in host or "youtu.be" in host

    def extract(self, url: str, config: dict) -> DownloadInfo:
        try:
            import yt_dlp
        except ImportError as exc:
            raise ExtractorError(
                "کتابخانه yt-dlp نصب نیست. install_offline.ps1 را اجرا کنید."
            ) from exc

        temp_dir = Path(tempfile.gettempdir()) / "DriveLinkUploader" / "youtube"
        temp_dir.mkdir(parents=True, exist_ok=True)

        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "format": "best[ext=mp4]/best",
            "outtmpl": str(temp_dir / "%(title)s.%(ext)s"),
        }

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)

                if info is None:
                    raise ExtractorError("اطلاعات ویدیو YouTube یافت نشد.")

                title = info.get("title") or "youtube_video"
                title = _sanitize_filename(title)
                ext = info.get("ext") or "mp4"
                filename = f"{title}.{ext}"

                formats = info.get("formats") or []
                best = _pick_streamable_format(formats, info)

                if best and best.get("url") and not best.get("acodec") == "none" and not best.get("vcodec") == "none":
                    return DownloadInfo(
                        url=best["url"],
                        filename=filename,
                        size=best.get("filesize") or best.get("filesize_approx"),
                        headers={"User-Agent": config["download"]["user_agent"]},
                    )

                return DownloadInfo(
                    url=url,
                    filename=filename,
                    size=info.get("filesize") or info.get("filesize_approx"),
                    headers={"User-Agent": config["download"]["user_agent"]},
                    requires_temp_file=True,
                    temp_file_path=str(temp_dir / filename),
                )
        except ExtractorError:
            raise
        except Exception as exc:
            raise ExtractorError(f"خطا در استخراج YouTube: {exc}") from exc


def download_youtube_to_temp(url: str, dest_path: Path, config: dict, progress_callback=None) -> Path:
    try:
        import yt_dlp
    except ImportError as exc:
        raise ExtractorError("کتابخانه yt-dlp نصب نیست.") from exc

    dest_path.parent.mkdir(parents=True, exist_ok=True)

    def _hook(d):
        if progress_callback and d.get("status") == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            current = d.get("downloaded_bytes") or 0
            if total:
                progress_callback(current, total)

    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "format": "best[ext=mp4]/best",
        "outtmpl": str(dest_path.with_suffix("")) + ".%(ext)s",
        "progress_hooks": [_hook],
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        if info is None:
            raise ExtractorError("دانلود YouTube ناموفق بود.")

        prepared = ydl.prepare_filename(info)
        prepared_path = Path(prepared)
        if prepared_path.exists():
            return prepared_path

    if dest_path.exists():
        return dest_path

    candidates = list(dest_path.parent.glob(f"{dest_path.stem}*"))
    if candidates:
        return candidates[0]

    raise ExtractorError("فایل YouTube پس از دانلود یافت نشد.")


def _pick_streamable_format(formats: list, info: dict) -> dict | None:
    for fmt in reversed(formats):
        if fmt.get("url") and fmt.get("vcodec") != "none" and fmt.get("acodec") != "none":
            return fmt
    return info if info.get("url") else None


def _sanitize_filename(name: str) -> str:
    return re.sub(r'[<>:"/\\|?*]', "_", name).strip() or "youtube_video"
