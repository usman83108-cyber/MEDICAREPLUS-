
import os
from PIL import Image

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "pdf"}

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def extract_text(filepath):
    ext = os.path.splitext(filepath)[1].lower()
    if ext == ".pdf":
        return "PDF uploaded. PDF text extraction is not enabled in this starter version."
    try:
        import pytesseract
        return pytesseract.image_to_string(Image.open(filepath))[:12000]
    except Exception:
        return "OCR is not configured on this server. Please review the original prescription manually."
