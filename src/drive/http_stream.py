from __future__ import annotations

import io
from typing import Callable

from googleapiclient.http import MediaIoBaseUpload

from src.download.stream import stream_http

ProgressCallback = Callable[[int, int | None, str], None]


class HTTPStreamReader(io.RawIOBase):
    """File-like reader that pulls bytes from an HTTP URL on demand."""

    def __init__(
        self,
        url: str,
        headers: dict | None,
        chunk_size: int,
        timeout: int,
        max_retries: int,
        total_size: int | None = None,
        progress_callback: Callable[[int, int | None], None] | None = None,
    ):
        super().__init__()
        self._url = url
        self._headers = headers or {}
        self._chunk_size = chunk_size
        self._timeout = timeout
        self._max_retries = max_retries
        self._total_size = total_size
        self._progress_callback = progress_callback
        self._iterator = None
        self._buffer = b""
        self._downloaded = 0
        self._closed = False

    def readable(self) -> bool:
        return True

    def _fill_buffer(self, min_size: int) -> None:
        if self._iterator is None:
            self._iterator = stream_http(
                url=self._url,
                headers=self._headers,
                chunk_size=self._chunk_size,
                timeout=self._timeout,
                max_retries=self._max_retries,
                total_size=self._total_size,
                progress_callback=self._on_stream_progress,
            )
        while len(self._buffer) < min_size:
            try:
                self._buffer += next(self._iterator)
            except StopIteration:
                break

    def _on_stream_progress(self, current: int, total: int | None) -> None:
        self._downloaded = current
        if self._progress_callback:
            self._progress_callback(current, total)

    def read(self, size: int = -1) -> bytes:
        if self._closed:
            return b""
        if size is None or size < 0:
            size = self._chunk_size
        self._fill_buffer(size)
        data = self._buffer[:size]
        self._buffer = self._buffer[size:]
        return data

    def readinto(self, b) -> int:
        data = self.read(len(b))
        n = len(data)
        b[:n] = data
        return n

    def close(self) -> None:
        self._closed = True
        super().close()
