from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import yaml

ROOT_DIR = Path(__file__).resolve().parent.parent

DEFAULT_CONFIG: dict[str, Any] = {
    "drive": {
        "default_folder_id": "",
        "chunk_size_mb": 8,
    },
    "download": {
        "timeout_seconds": 300,
        "max_retries": 5,
        "user_agent": "DriveLinkUploader/1.0",
    },
    "web": {
        "host": "127.0.0.1",
        "port": 8080,
    },
    "credentials": {
        "client_secret_path": "credentials/client_secret.json",
    },
    "tokens": {
        "token_path": "tokens/token.json",
    },
}


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(base)
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def load_config(config_path: Path | None = None) -> dict[str, Any]:
    config = copy.deepcopy(DEFAULT_CONFIG)
    candidates = [
        config_path,
        ROOT_DIR / "config.yaml",
        ROOT_DIR / "config.example.yaml",
    ]
    for candidate in candidates:
        if candidate and candidate.exists():
            with candidate.open(encoding="utf-8") as fh:
                loaded = yaml.safe_load(fh) or {}
            config = _deep_merge(config, loaded)
            break
    return config


def resolve_path(relative: str) -> Path:
    path = Path(relative)
    if path.is_absolute():
        return path
    return ROOT_DIR / path
