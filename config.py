import os
from pathlib import Path
from secrets import token_hex

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent


def settings():
    load_dotenv(ROOT / ".env")
    limit = min(20, max(1, int(os.getenv("MAX_UPLOAD_MB", "20")))) * 1024**2
    secret = os.getenv("SECRET_KEY")
    secure = os.getenv("SESSION_COOKIE_SECURE") == "1"
    if not secret or secret == "replace-with-a-secure-random-key":
        if secure:
            raise RuntimeError("Set a random SECRET_KEY before enabling HTTPS cookies.")
        secret = token_hex(32)
    return {
        "SECRET_KEY": secret,
        "SQLALCHEMY_DATABASE_URI": os.getenv("DATABASE_URL") or "sqlite:///cloudnotes.db",
        "UPLOAD_DIRECTORY": Path(os.environ["UPLOAD_DIRECTORY"]) if os.getenv("UPLOAD_DIRECTORY") else ROOT / "uploads",
        "STORAGE_PROVIDER": os.getenv("STORAGE_PROVIDER", "local").lower(),
        "AWS_REGION": os.getenv("AWS_REGION") or "ap-south-1",
        "AWS_S3_BUCKET": os.getenv("AWS_S3_BUCKET"),
        "AWS_PROFILE": os.getenv("AWS_PROFILE") or None,
        "MAX_FILE_BYTES": limit,
        # Leave room for multipart headers and the note fields.
        "MAX_CONTENT_LENGTH": limit + 64 * 1024,
        "SESSION_COOKIE_SECURE": secure,
        "TRUST_PROXY_PROTO": os.getenv("TRUST_PROXY_PROTO") == "1",
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "MAX_FORM_PARTS": 30,
    }
