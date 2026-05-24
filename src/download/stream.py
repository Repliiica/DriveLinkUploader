from __future__ import annotations

import time
from typing import Callable, Iterator

import httpx

ProgressCallback = Callable[[int, int | None], None]


class StreamDownloadError(Exception):
    pass


def stream_http(
    url: str,
    headers: dict | None = None,
    chunk_size: int = 8 * 1024 * 1024,
    timeout: int = 300,
    max_retries: int = 5,
    start_byte: int = 0,
    progress_callback: ProgressCallback | None = None,
    total_size: int | None = None,
) -> Iterator[bytes]:
    """Yield HTTP response body in chunks with retry and Range resume."""
    merged_headers = dict(headers or {})
    attempt = 0
    offset = start_byte

    while attempt <= max_retries:
        req_headers = dict(merged_headers)
        if offset > 0:
            req_headers["Range"] = f"bytes={offset}-"

        try:
            with httpx.Client(follow_redirects=True, timeout=timeout) as client:
                with client.stream("GET", url, headers=req_headers) as response:
                    if response.status_code not in (200, 206):
                        response.read()
                        raise StreamDownloadError(
                            f"HTTP {response.status_code} برای {url}"
                        )

                    if total_size is None:
                        cl = response.headers.get("content-length")
                        if cl and cl.isdigit():
                            if response.status_code == 206:
                                content_range = response.headers.get("content-range", "")
                                if "/" in content_range:
                                    total_part = content_range.split("/")[-1]
                                    if total_part.isdigit():
                                        total_size = int(total_part)
                            else:
                                total_size = int(cl)

                    for chunk in response.iter_bytes(chunk_size):
                        if not chunk:
                            continue
                        offset += len(chunk)
                        if progress_callback:
                            progress_callback(offset, total_size)
                        yield chunk
                    return
        except (httpx.HTTPError, StreamDownloadError) as exc:
            attempt += 1
            if attempt > max_retries:
                raise StreamDownloadError(
                    f"دانلود پس از {max_retries} تلاش ناموفق: {exc}"
                ) from exc
            time.sleep(min(2 ** attempt, 30))


def head_info(
    url: str,
    headers: dict | None = None,
    timeout: int = 300,
) -> tuple[int | None, dict]:
    merged_headers = dict(headers or {})
    with httpx.Client(follow_redirects=True, timeout=timeout) as client:
        response = client.head(url, headers=merged_headers)
        if response.status_code >= 400:
            response = client.get(url, headers=merged_headers)
            response.close()
        size_header = response.headers.get("content-length")
        size = int(size_header) if size_header and size_header.isdigit() else None
        return size, dict(response.headers)
