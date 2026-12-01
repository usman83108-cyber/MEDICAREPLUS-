# MediCare+ — Flask website

## Project structure
- `app.py`: Flask app and page/API routes
- `public/`: Jinja HTML templates, CSS, JavaScript and images
- `backend/`: database, authentication, reminders, OCR and refill helpers
- `uploads/`: private uploaded prescription files (not served as public static files)

## Run locally
Python 3.10+ recommended.
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000

## GitHub
Extract the ZIP first, then upload the extracted project files/folders to the repository root. Do not upload the ZIP as the only repository file.
```bash
git init
git add .
git commit -m "Add MediCare+ Flask website"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/MediCare-Plus.git
git push -u origin main
```

## Render
This repository includes `render.yaml` and `Procfile`.
- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn app:app`
- Set `SECRET_KEY` to a long random value (Render blueprint generates one).
- SQLite and uploaded files on Render's ephemeral filesystem can be lost on redeploy/restart. For persistent data, attach a paid persistent disk and set `DATABASE_PATH` to a path on that disk, and store uploads in persistent/private object storage. Do not use this starter with real patient data until security, privacy, backups and legal compliance have been reviewed.

## Current prototype functionality
Account registration/login; medicine add/remove/stock updates; dose taken/skipped logs; basic browser notifications while reminders page is open; low-stock list; prescription file upload; optional image OCR if Tesseract is installed; personal activity/report views.

Not yet implemented: real pharmacy ordering, payment, verified drug interaction service, caregiver invitation/sharing, guaranteed background notifications, PDF OCR, clinical decision support. OCR results must be checked against the original prescription. The app does not diagnose, prescribe or recommend dosage.
