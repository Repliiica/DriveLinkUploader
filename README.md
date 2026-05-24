# DriveLinkUploader

ابزار Python برای استخراج لینک دانلود از YouTube، Mega، MediaFire و لینک‌های مستقیم، و آپلود خودکار روی Google Drive — **بدون authorize مکرر**.

## قابلیت‌ها

- استخراج لینک از: **YouTube**, **Mega**, **MediaFire**, **لینک مستقیم**
- آپلود stream به Google Drive (بدون پر کردن RAM برای فایل‌های با اندازه مشخص)
- OAuth یک‌بار + refresh token دائمی
- CLI و Web UI محلی
- نصب **offline** از wheel های vendored (مناسب ایران)

## پیش‌نیاز

- Python 3.11+
- حساب Google
- پروژه Google Cloud با Drive API فعال

## مرحله ۱ — Google Cloud OAuth (یک‌بار)

1. به [Google Cloud Console](https://console.cloud.google.com/) بروید
2. پروژه جدید بسازید
3. **Google Drive API** را فعال کنید
4. **OAuth consent screen** را تنظیم کنید
5. **Credentials → Create Credentials → OAuth client ID → Desktop app**
6. فایل JSON را دانلود کنید و به این مسیر کپی کنید:

```
credentials/client_secret.json
```

> **مهم:** اگر app در حالت Testing است، refresh token بعد از 7 روز منقضی می‌شود. برای استفاده دائمی app را Publish کنید یا خودتان را test user اضافه کنید.

## مرحله ۲ — Vendor wheels (روی سیستم با VPN)

روی سیستمی که pip به PyPI دسترسی دارد:

```powershell
cd Drive
.\scripts\download_vendor.ps1
git add vendor/
git commit -m "Add offline vendor wheels"
git push
```

## مرحله ۳ — نصب offline (ایران)

```powershell
cd Drive
python -m venv .venv
.\.venv\Scripts\Activate.ps1
.\scripts\install_offline.ps1
```

## مرحله ۴ — تنظیم config (اختیاری)

```powershell
copy config.example.yaml config.yaml
```

در `config.yaml` می‌توانید `default_folder_id` پوشه مقصد Drive را تنظیم کنید.

## مرحله ۵ — احراز هویت (یک‌بار)

```powershell
python -m src.main auth
```

مرورگر باز می‌شود → Google account → Allow. توکن در `tokens/token.json` ذخیره می‌شود.

بررسی وضعیت:

```powershell
python -m src.main status
```

## استفاده — CLI

```powershell
# آپلود یک لینک
python -m src.main upload "https://www.youtube.com/watch?v=VIDEO_ID"
python -m src.main upload "https://mega.nz/file/XXXX#YYYY"
python -m src.main upload "https://www.mediafire.com/file/XXXX/file.zip"
python -m src.main upload "https://example.com/file.zip"

# آپلود چند لینک از فایل
python -m src.main upload --file links.txt

# آپلود در پوشه خاص Drive
python -m src.main upload "URL" --folder-id YOUR_FOLDER_ID
```

## استفاده — Web UI

```powershell
python -m src.main web
```

مرورگر: `http://127.0.0.1:8080`

لینک را paste کنید → آپلود → لینک Drive

## ساختار پروژه

```
Drive/
├── credentials/client_secret.json   # شما (gitignore)
├── tokens/token.json                # auto (gitignore)
├── vendor/                          # wheel های offline
├── scripts/
│   ├── download_vendor.ps1
│   └── install_offline.ps1
└── src/
    ├── main.py          # CLI
    ├── web_app.py       # Web UI
    ├── auth/            # OAuth
    ├── extractors/      # YouTube, Mega, MediaFire, Direct
    ├── download/        # HTTP stream
    └── drive/           # Drive upload
```

## عیب‌یابی

### «هنوز authorize نشده‌اید»
```powershell
python -m src.main auth
```

### «refresh_token دریافت نشد»
```powershell
python -m src.main auth --force
```

### «کتابخانه نصب نیست»
vendor/ خالی است. `download_vendor.ps1` را با VPN اجرا کنید.

### YouTube block می‌شود
در ایران ممکن است نیاز به VPN برای دسترسی به YouTube داشته باشید.

### Mega — کلید فایل
لینک کامل با `#key` بدهید:
```
https://mega.nz/file/FILE_ID#DECRYPTION_KEY
```

### Quota Drive
حساب رایگان Google: 15GB. فایل‌های بزرگ‌تر quota مصرف می‌کنند.

## محدودیت‌ها

- سایت‌های captcha/login (Rapidgator، 1fichier premium) پشتیبانی نمی‌شوند
- پوشه Mega (folder link) پشتیبانی نمی‌شود — فقط فایل
- YouTube: اگر video+audio جدا باشد، ابتدا temp download می‌شود

## License

MIT — استفاده شخصی
