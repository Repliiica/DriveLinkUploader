from __future__ import annotations

import json
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from src.config import resolve_path

SCOPES = ["https://www.googleapis.com/auth/drive.file"]


class GoogleAuthError(Exception):
    pass


def get_token_path(config: dict) -> Path:
    return resolve_path(config["tokens"]["token_path"])


def get_client_secret_path(config: dict) -> Path:
    return resolve_path(config["credentials"]["client_secret_path"])


def load_credentials(config: dict) -> Credentials | None:
    token_path = get_token_path(config)
    if not token_path.exists():
        return None
    return Credentials.from_authorized_user_file(str(token_path), SCOPES)


def save_credentials(credentials: Credentials, config: dict) -> None:
    token_path = get_token_path(config)
    token_path.parent.mkdir(parents=True, exist_ok=True)
    token_path.write_text(credentials.to_json(), encoding="utf-8")


def authenticate(config: dict, force: bool = False) -> Credentials:
    token_path = get_token_path(config)
    client_secret_path = get_client_secret_path(config)

    if not client_secret_path.exists():
        raise GoogleAuthError(
            f"فایل client_secret.json یافت نشد: {client_secret_path}\n"
            "از Google Cloud Console یک OAuth Desktop app بسازید و فایل را در credentials/ قرار دهید."
        )

    credentials = None if force else load_credentials(config)

    if credentials and credentials.valid:
        return credentials

    if credentials and credentials.expired and credentials.refresh_token:
        credentials.refresh(Request())
        save_credentials(credentials, config)
        return credentials

    flow = InstalledAppFlow.from_client_secrets_file(str(client_secret_path), SCOPES)
    credentials = flow.run_local_server(
        port=0,
        access_type="offline",
        prompt="consent",
    )

    if not credentials.refresh_token:
        raise GoogleAuthError(
            "refresh_token دریافت نشد. دوباره با --force اجرا کنید:\n"
            "  python -m src.main auth --force"
        )

    save_credentials(credentials, config)
    return credentials


def get_drive_service(config: dict, force_auth: bool = False):
    credentials = authenticate(config, force=force_auth)
    return build("drive", "v3", credentials=credentials, cache_discovery=False)


def token_status(config: dict) -> dict:
    credentials = load_credentials(config)
    if not credentials:
        return {"authenticated": False, "message": "هنوز authorize نشده‌اید."}

    if credentials.valid:
        return {"authenticated": True, "message": "توکن معتبر است."}

    if credentials.expired and credentials.refresh_token:
        try:
            credentials.refresh(Request())
            save_credentials(credentials, config)
            return {"authenticated": True, "message": "توکن refresh شد."}
        except Exception as exc:
            return {
                "authenticated": False,
                "message": f"refresh ناموفق: {exc}. دوباره auth کنید.",
            }

    return {
        "authenticated": False,
        "message": "توکن منقضی شده. python -m src.main auth --force",
    }
