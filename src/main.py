from __future__ import annotations

import argparse
import sys
from pathlib import Path

from rich.console import Console
from rich.progress import BarColumn, Progress, TaskProgressColumn, TextColumn

from src.auth.google_auth import GoogleAuthError, authenticate, token_status
from src.config import ROOT_DIR, load_config
from src.extractors.base import ExtractorError
from src.pipeline import UploadPipelineError, process_url

console = Console()


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="DriveLinkUploader",
        description="استخراج لینک دانلود و آپلود خودکار روی Google Drive",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    auth_parser = sub.add_parser("auth", help="احراز هویت یک‌بار Google Drive")
    auth_parser.add_argument("--force", action="store_true", help="authorize مجدد")

    status_parser = sub.add_parser("status", help="وضعیت توکن OAuth")
    status_parser.add_argument("--config", type=Path, default=None)

    upload_parser = sub.add_parser("upload", help="آپلود لینک به Drive")
    upload_parser.add_argument("urls", nargs="*", help="لینک(ها)")
    upload_parser.add_argument("--file", "-f", type=Path, help="فایل متنی لینک‌ها")
    upload_parser.add_argument("--folder-id", help="شناسه پوشه مقصد Drive")
    upload_parser.add_argument("--config", type=Path, default=None)

    web_parser = sub.add_parser("web", help="راه‌اندازی رابط وب محلی")
    web_parser.add_argument("--config", type=Path, default=None)
    web_parser.add_argument("--host", default=None)
    web_parser.add_argument("--port", type=int, default=None)

    return parser


def _load_urls_from_file(path: Path) -> list[str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.strip().startswith("#")]


def _make_progress_callback(task_id, progress: Progress):
    def callback(current: int, total: int | None, phase: str):
        if total:
            progress.update(task_id, total=total, completed=current, description=phase)
        else:
            progress.update(task_id, completed=current, description=phase)

    return callback


def cmd_auth(args, config: dict) -> int:
    try:
        authenticate(config, force=args.force)
        console.print("[green]✓[/green] احراز هویت موفق. توکن در tokens/token.json ذخیره شد.")
        return 0
    except GoogleAuthError as exc:
        console.print(f"[red]خطا:[/red] {exc}")
        return 1


def cmd_status(args, config: dict) -> int:
    status = token_status(config)
    color = "green" if status["authenticated"] else "red"
    console.print(f"[{color}]{status['message']}[/{color}]")
    return 0 if status["authenticated"] else 1


def cmd_upload(args, config: dict) -> int:
    urls: list[str] = list(args.urls or [])
    if args.file:
        if not args.file.exists():
            console.print(f"[red]فایل یافت نشد:[/red] {args.file}")
            return 1
        urls.extend(_load_urls_from_file(args.file))

    if not urls:
        console.print("[red]حداقل یک لینک یا --file لازم است.[/red]")
        return 1

    failed = 0
    for url in urls:
        console.print(f"\n[bold]در حال پردازش:[/bold] {url}")
        with Progress(
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            console=console,
        ) as progress:
            task_id = progress.add_task("extract", total=None)

            def callback(current, total, phase):
                if total and progress.tasks[task_id].total != total:
                    progress.update(task_id, total=total)
                progress.update(task_id, completed=current, description=phase)

            try:
                result = process_url(
                    url=url,
                    config=config,
                    folder_id=args.folder_id,
                    progress_callback=callback,
                )
                link = result.get("webViewLink") or f"https://drive.google.com/file/d/{result['id']}/view"
                console.print(f"[green]✓[/green] {result.get('name')} → {link}")
            except (ExtractorError, UploadPipelineError) as exc:
                console.print(f"[red]✗[/red] {exc}")
                failed += 1
            except Exception as exc:
                console.print(f"[red]✗[/red] خطای غیرمنتظره: {exc}")
                failed += 1

    return 1 if failed else 0


def cmd_web(args, config: dict) -> int:
    from src.web_app import run_web

    host = args.host or config["web"]["host"]
    port = args.port or config["web"]["port"]
    run_web(config, host=host, port=port)
    return 0


def main(argv: list[str] | None = None) -> int:
    if str(ROOT_DIR) not in sys.path:
        sys.path.insert(0, str(ROOT_DIR))

    parser = _build_parser()
    args = parser.parse_args(argv)
    config = load_config(getattr(args, "config", None))

    commands = {
        "auth": cmd_auth,
        "status": cmd_status,
        "upload": cmd_upload,
        "web": cmd_web,
    }
    return commands[args.command](args, config)


if __name__ == "__main__":
    raise SystemExit(main())
