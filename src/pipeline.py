from __future__ import annotations

import io
from pathlib import Path
from typing import Callable

from src.auth.google_auth import get_drive_service
from src.download.stream import stream_http
from src.drive.uploader import upload_from_file, upload_from_stream
from src.extractors.base import DownloadInfo, ExtractorError
from src.extractors.mega import download_mega_to_temp
from src.extractors.registry import extract_download_info
from src.extractors.youtube import download_youtube_to_temp

ProgressCallback = Callable[[int, int | None, str], None]


class UploadPipelineError(Exception):
    pass


def process_url(
    url: str,
    config: dict,
    folder_id: str | None = None,
    progress_callback: ProgressCallback | None = None,
    force_auth: bool = False,
) -> dict:
    """Extract download info and upload to Google Drive."""
    info = extract_download_info(url, config)
    target_folder = folder_id or config["drive"]["default_folder_id"] or None
    service = get_drive_service(config, force_auth=force_auth)

    if info.requires_temp_file:
        return _upload_via_temp_file(
            service=service,
            source_url=url,
            info=info,
            config=config,
            folder_id=target_folder,
            progress_callback=progress_callback,
        )

    return upload_from_stream(
        service=service,
        filename=info.filename,
        url=info.url,
        headers=info.headers,
        config=config,
        folder_id=target_folder,
        file_size=info.size,
        progress_callback=progress_callback,
    )


def _upload_via_temp_file(
    service,
    source_url: str,
    info: DownloadInfo,
    config: dict,
    folder_id: str | None,
    progress_callback: ProgressCallback | None,
) -> dict:
    if not info.temp_file_path:
        raise UploadPipelineError("مسیر temp file مشخص نیست.")

    temp_path = Path(info.temp_file_path)
    extractor_name = _detect_extractor_name(source_url)

    def download_progress(current: int, total: int):
        if progress_callback:
            progress_callback(current, total, "download")

    try:
        if extractor_name == "mega":
            local_path = download_mega_to_temp(
                source_url, temp_path, config, progress_callback=download_progress
            )
        elif extractor_name == "youtube":
            local_path = download_youtube_to_temp(
                source_url, temp_path, config, progress_callback=download_progress
            )
        else:
            local_path = _download_url_to_file(
                info.url, temp_path, info.headers, config, download_progress
            )

        return upload_from_file(
            service=service,
            file_path=local_path,
            filename=info.filename,
            config=config,
            folder_id=folder_id,
            progress_callback=progress_callback,
        )
    finally:
        if temp_path.exists():
            try:
                temp_path.unlink()
            except OSError:
                pass


def _download_url_to_file(
    url: str,
    dest: Path,
    headers: dict,
    config: dict,
    progress_callback: Callable[[int, int], None] | None,
) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    downloaded = 0
    with dest.open("wb") as fh:
        for chunk in stream_http(
            url=url,
            headers=headers,
            chunk_size=config["drive"]["chunk_size_mb"] * 1024 * 1024,
            timeout=config["download"]["timeout_seconds"],
            max_retries=config["download"]["max_retries"],
            progress_callback=lambda c, t: progress_callback(c, t or 0) if progress_callback else None,
        ):
            fh.write(chunk)
            downloaded += len(chunk)
    return dest


def _detect_extractor_name(url: str) -> str:
    lower = url.lower()
    if "mega.nz" in lower or "mega.co.nz" in lower:
        return "mega"
    if "youtube.com" in lower or "youtu.be" in lower:
        return "youtube"
    return "direct"
