from __future__ import annotations

import asyncio
import uuid
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from src.auth.google_auth import token_status
from src.config import load_config
from src.extractors.base import ExtractorError
from src.pipeline import UploadPipelineError, process_url

app = FastAPI(title="DriveLinkUploader", version="1.0.0")

CONFIG = load_config()
JOBS: dict[str, dict[str, Any]] = {}


class UploadRequest(BaseModel):
    url: str = Field(..., min_length=1)
    folder_id: str | None = None


class JobStatus(BaseModel):
    job_id: str
    status: str
    progress: float
    phase: str
    message: str
    result: dict | None = None


INDEX_HTML = """<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>DriveLinkUploader</title>
  <style>
    * { box-sizing: border-box; }
    body {
      font-family: 'Segoe UI', Tahoma, sans-serif;
      background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);
      color: #e2e8f0;
      min-height: 100vh;
      margin: 0;
      padding: 2rem;
    }
    .container { max-width: 720px; margin: 0 auto; }
    h1 { font-size: 1.75rem; margin-bottom: 0.25rem; }
    .subtitle { color: #94a3b8; margin-bottom: 2rem; }
    .card {
      background: rgba(30, 41, 59, 0.8);
      border: 1px solid #334155;
      border-radius: 12px;
      padding: 1.5rem;
      margin-bottom: 1rem;
    }
    label { display: block; margin-bottom: 0.5rem; font-weight: 600; }
    input[type="text"], input[type="url"] {
      width: 100%;
      padding: 0.75rem 1rem;
      border: 1px solid #475569;
      border-radius: 8px;
      background: #0f172a;
      color: #f1f5f9;
      font-size: 1rem;
    }
    input:focus { outline: 2px solid #3b82f6; border-color: transparent; }
    button {
      margin-top: 1rem;
      width: 100%;
      padding: 0.875rem;
      background: #3b82f6;
      color: white;
      border: none;
      border-radius: 8px;
      font-size: 1rem;
      font-weight: 600;
      cursor: pointer;
    }
    button:hover { background: #2563eb; }
    button:disabled { background: #64748b; cursor: not-allowed; }
    .progress-wrap { margin-top: 1rem; display: none; }
    .progress-bar {
      height: 8px;
      background: #334155;
      border-radius: 4px;
      overflow: hidden;
    }
    .progress-fill {
      height: 100%;
      background: linear-gradient(90deg, #3b82f6, #06b6d4);
      width: 0%;
      transition: width 0.3s;
    }
    .status { margin-top: 0.75rem; color: #94a3b8; font-size: 0.9rem; }
    .result {
      margin-top: 1rem;
      padding: 1rem;
      background: #064e3b;
      border-radius: 8px;
      display: none;
    }
    .result a { color: #6ee7b7; word-break: break-all; }
    .error {
      margin-top: 1rem;
      padding: 1rem;
      background: #7f1d1d;
      border-radius: 8px;
      display: none;
    }
    .auth-badge {
      display: inline-block;
      padding: 0.25rem 0.75rem;
      border-radius: 999px;
      font-size: 0.85rem;
      margin-bottom: 1rem;
    }
    .auth-ok { background: #064e3b; color: #6ee7b7; }
    .auth-no { background: #7f1d1d; color: #fca5a5; }
  </style>
</head>
<body>
  <div class="container">
    <h1>DriveLinkUploader</h1>
    <p class="subtitle">لینک را paste کنید — استخراج و آپلود روی Google Drive</p>
    <div id="authBadge" class="auth-badge">در حال بررسی...</div>
    <div class="card">
      <label for="url">لینک دانلود</label>
      <input type="url" id="url" placeholder="https://youtube.com/... یا mega.nz یا mediafire.com یا لینک مستقیم">
      <label for="folderId" style="margin-top:1rem">شناسه پوشه Drive (اختیاری)</label>
      <input type="text" id="folderId" placeholder="خالی = root">
      <button id="uploadBtn" onclick="startUpload()">آپلود به Drive</button>
      <div class="progress-wrap" id="progressWrap">
        <div class="progress-bar"><div class="progress-fill" id="progressFill"></div></div>
        <div class="status" id="statusText">...</div>
      </div>
      <div class="result" id="resultBox">
        <strong>آپلود موفق!</strong><br>
        <a id="resultLink" href="#" target="_blank"></a>
      </div>
      <div class="error" id="errorBox"></div>
    </div>
  </div>
  <script>
    async function checkAuth() {
      const res = await fetch('/api/auth/status');
      const data = await res.json();
      const badge = document.getElementById('authBadge');
      badge.textContent = data.message;
      badge.className = 'auth-badge ' + (data.authenticated ? 'auth-ok' : 'auth-no');
    }

    async function startUpload() {
      const url = document.getElementById('url').value.trim();
      const folderId = document.getElementById('folderId').value.trim() || null;
      if (!url) { alert('لینک را وارد کنید'); return; }

      document.getElementById('uploadBtn').disabled = true;
      document.getElementById('progressWrap').style.display = 'block';
      document.getElementById('resultBox').style.display = 'none';
      document.getElementById('errorBox').style.display = 'none';
      document.getElementById('progressFill').style.width = '0%';
      document.getElementById('statusText').textContent = 'شروع...';

      const res = await fetch('/api/upload', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url, folder_id: folderId })
      });
      const { job_id } = await res.json();
      pollJob(job_id);
    }

    async function pollJob(jobId) {
      const interval = setInterval(async () => {
        const res = await fetch('/api/jobs/' + jobId);
        const job = await res.json();
        document.getElementById('progressFill').style.width = job.progress + '%';
        document.getElementById('statusText').textContent = job.phase + ' — ' + job.message;

        if (job.status === 'done') {
          clearInterval(interval);
          document.getElementById('uploadBtn').disabled = false;
          document.getElementById('resultBox').style.display = 'block';
          const link = job.result.webViewLink || ('https://drive.google.com/file/d/' + job.result.id + '/view');
          document.getElementById('resultLink').href = link;
          document.getElementById('resultLink').textContent = link;
        } else if (job.status === 'error') {
          clearInterval(interval);
          document.getElementById('uploadBtn').disabled = false;
          document.getElementById('errorBox').style.display = 'block';
          document.getElementById('errorBox').textContent = job.message;
        }
      }, 1000);
    }

    checkAuth();
  </script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
async def index():
    return INDEX_HTML


@app.get("/api/auth/status")
async def auth_status():
    return token_status(CONFIG)


@app.post("/api/upload")
async def start_upload(body: UploadRequest):
    status = token_status(CONFIG)
    if not status["authenticated"]:
        raise HTTPException(status_code=401, detail=status["message"])

    job_id = str(uuid.uuid4())
    JOBS[job_id] = {
        "status": "running",
        "progress": 0.0,
        "phase": "extract",
        "message": "در حال استخراج لینک...",
        "result": None,
    }

    asyncio.create_task(_run_job(job_id, body.url, body.folder_id))
    return {"job_id": job_id}


@app.get("/api/jobs/{job_id}")
async def get_job(job_id: str):
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="job یافت نشد")
    return job


async def _run_job(job_id: str, url: str, folder_id: str | None):
    job = JOBS[job_id]

    def progress_callback(current: int, total: int | None, phase: str):
        if total and total > 0:
            pct = min(100.0, (current / total) * 100)
        else:
            pct = min(99.0, job["progress"] + 1)
        job["progress"] = pct
        job["phase"] = phase
        job["message"] = f"{current:,} / {total:,}" if total else f"{current:,} bytes"

    try:
        result = await asyncio.to_thread(
            process_url,
            url,
            CONFIG,
            folder_id,
            progress_callback,
        )
        job["status"] = "done"
        job["progress"] = 100.0
        job["phase"] = "done"
        job["message"] = "آپلود کامل شد"
        job["result"] = result
    except (ExtractorError, UploadPipelineError) as exc:
        job["status"] = "error"
        job["message"] = str(exc)
    except Exception as exc:
        job["status"] = "error"
        job["message"] = f"خطا: {exc}"


def run_web(config: dict | None = None, host: str = "127.0.0.1", port: int = 8080):
    import uvicorn

    global CONFIG
    if config:
        CONFIG = config

    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    run_web()
