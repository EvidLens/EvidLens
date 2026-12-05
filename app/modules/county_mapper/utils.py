"""Shared utilities."""
import re
from datetime import datetime, timezone
from pathlib import Path
from fastapi import HTTPException, UploadFile
from .constants import ALLOWED_IMPORT_EXTENSIONS, MAX_UPLOAD_BYTES

def slugify(value: str) -> str:
    value = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower())
    return value.strip("-")

def utcnow():
    return datetime.now(timezone.utc)

async def validate_upload(upload: UploadFile) -> bytes:
    suffix = Path(upload.filename or "").suffix.lower()
    if suffix not in ALLOWED_IMPORT_EXTENSIONS:
        raise HTTPException(415, f"Unsupported file type: {suffix}")
    data = await upload.read(MAX_UPLOAD_BYTES + 1)
    if not data:
        raise HTTPException(400, "The uploaded file is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Upload exceeds the 25 MB limit.")
    return data

def safe_float(value):
    try:
        if value is None or value == "":
            return None
        result = float(value)
        return result if result == result and abs(result) != float("inf") else None
    except (TypeError, ValueError):
        return None
