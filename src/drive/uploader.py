from __future__ import annotations

import io
import mimetypes
from pathlib import Path
from typing import Callable

import httpx
from googleapiclient.http import MediaFileUpload, MediaIoBaseUpload

from src.drive.http_stream import HTTPStreamReader
from src.download.stream import stream_http

ProgressCallback = Callable[[int, int | None, str], None]


class DriveUploadError(Exception):
    pass


def _guess_mimetype(filename: str) -> str:
    mime, _ = mimetypes.guess_type(filename)
    return mime or "application/octet-stream"


def _create_file_metadata(filename: str, folder_id: str | None) -> dict:
    metadata = {"name": filename}
    if folder_id:
        metadata["parents"] = [folder_id]
    return metadata


def upload_from_stream(
    service,
    filename: str,
    url: str,
    headers: dict | None,
    config: dict,
    folder_id: str | None = None,
    file_size: int | None = None,
    progress_callback: ProgressCallback | None = None,
) -> dict:
    chunk_size = config["drive"]["chunk_size_mb"] * 1024 * 1024
    timeout = config["download"]["timeout_seconds"]
    max_retries = config["download"]["max_retries"]

    metadata = _create_file_metadata(filename, folder_id)
    mimetype = _guess_mimetype(filename)

    if file_size is None:
        try:
            with httpx.Client(follow_redirects=True, timeout=timeout) as client:
                head = client.head(url, headers=headers or {})
                if head.status_code >= 400:
                    head = client.get(url, headers=headers or {})
                    head.close()
                cl = head.headers.get("content-length")
                if cl and cl.isdigit():
                    file_size = int(cl)
        except httpx.HTTPError:
            file_size = None

    if file_size is not None:
        return _resumable_stream_upload(
            service=service,
            metadata=metadata,
            mimetype=mimetype,
            url=url,
            headers=headers,
            file_size=file_size,
            chunk_size=chunk_size,
            timeout=timeout,
            max_retries=max_retries,
            progress_callback=progress_callback,
        )

    return _temp_buffer_upload(
        service=service,
        metadata=metadata,
        mimetype=mimetype,
        url=url,
        headers=headers,
        chunk_size=chunk_size,
        timeout=timeout,
        max_retries=max_retries,
        progress_callback=progress_callback,
    )


def _resumable_stream_upload(
    service,
    metadata: dict,
    mimetype: str,
    url: str,
    headers: dict | None,
    file_size: int,
    chunk_size: int,
    timeout: int,
    max_retries: int,
    progress_callback: ProgressCallback | None,
) -> dict:
    def on_download_progress(current: int, total: int | None):
        if progress_callback:
            progress_callback(current, total or file_size, "download")

    stream = HTTPStreamReader(
        url=url,
        headers=headers,
        chunk_size=chunk_size,
        timeout=timeout,
        max_retries=max_retries,
        total_size=file_size,
        progress_callback=on_download_progress,
    )

    buffered = io.BufferedReader(stream, buffer_size=chunk_size)
    media = MediaIoBaseUpload(buffered, mimetype=mimetype, chunksize=chunk_size, resumable=True)
    request = service.files().create(body=metadata, media_body=media, fields="id,name,webViewLink")

    response = None
    while response is None:
        try:
            status, response = request.next_chunk()
            if status and progress_callback:
                progress_callback(int(status.resumable_progress), file_size, "upload")
        except Exception as exc:
            raise DriveUploadError(f"خطای آپلود Drive: {exc}") from exc

    stream.close()

    if progress_callback:
        progress_callback(file_size, file_size, "done")

    return response


def _temp_buffer_upload(
    service,
    metadata: dict,
    mimetype: str,
    url: str,
    headers: dict | None,
    chunk_size: int,
    timeout: int,
    max_retries: int,
    progress_callback: ProgressCallback | None,
) -> dict:
    buffer = io.BytesIO()
    downloaded = 0

    def on_progress(current: int, total: int | None):
        nonlocal downloaded
        downloaded = current
        if progress_callback:
            progress_callback(current, total, "download")

    for chunk in stream_http(
        url=url,
        headers=headers,
        chunk_size=chunk_size,
        timeout=timeout,
        max_retries=max_retries,
        progress_callback=on_progress,
    ):
        buffer.write(chunk)

    buffer.seek(0)
    total = buffer.getbuffer().nbytes
    media = MediaIoBaseUpload(buffer, mimetype=mimetype, chunksize=chunk_size, resumable=True)
    request = service.files().create(body=metadata, media_body=media, fields="id,name,webViewLink")

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status and progress_callback:
            progress_callback(int(status.resumable_progress), total, "upload")

    if progress_callback:
        progress_callback(total, total, "done")

    return response


def upload_from_file(
    service,
    file_path: Path,
    filename: str | None,
    config: dict,
    folder_id: str | None = None,
    progress_callback: ProgressCallback | None = None,
) -> dict:
    path = Path(file_path)
    if not path.exists():
        raise DriveUploadError(f"فایل یافت نشد: {path}")

    upload_name = filename or path.name
    chunk_size = config["drive"]["chunk_size_mb"] * 1024 * 1024
    metadata = _create_file_metadata(upload_name, folder_id)
    mimetype = _guess_mimetype(upload_name)
    file_size = path.stat().st_size

    media = MediaFileUpload(str(path), mimetype=mimetype, chunksize=chunk_size, resumable=True)
    request = service.files().create(body=metadata, media_body=media, fields="id,name,webViewLink")

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status and progress_callback:
            progress_callback(int(status.resumable_progress), file_size, "upload")

    if progress_callback:
        progress_callback(file_size, file_size, "done")

    return response
