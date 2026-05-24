from __future__ import annotations

from src.extractors.base import BaseExtractor, DownloadInfo, ExtractorError
from src.extractors.direct import DirectExtractor
from src.extractors.mediafire import MediaFireExtractor
from src.extractors.mega import MegaExtractor
from src.extractors.youtube import YouTubeExtractor

EXTRACTORS: list[BaseExtractor] = [
    YouTubeExtractor(),
    MediaFireExtractor(),
    MegaExtractor(),
    DirectExtractor(),
]


def get_extractor(url: str) -> BaseExtractor:
    for extractor in EXTRACTORS:
        if extractor.can_handle(url):
            return extractor
    return DirectExtractor()


def extract_download_info(url: str, config: dict) -> DownloadInfo:
    url = url.strip()
    if not url:
        raise ExtractorError("لینک خالی است.")

    extractor = get_extractor(url)
    try:
        return extractor.extract(url, config)
    except ExtractorError:
        raise
    except Exception as exc:
        raise ExtractorError(f"خطا در extractor ({extractor.name}): {exc}") from exc
