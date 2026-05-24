from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class DownloadInfo:
    url: str
    filename: str
    size: int | None = None
    headers: dict[str, str] = field(default_factory=dict)
    requires_temp_file: bool = False
    temp_file_path: str | None = None


class ExtractorError(Exception):
    pass


class BaseExtractor(ABC):
    name: str = "base"

    @abstractmethod
    def can_handle(self, url: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    def extract(self, url: str, config: dict) -> DownloadInfo:
        raise NotImplementedError
