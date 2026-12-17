import os
from urllib.parse import urlsplit

from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False, interpolate=False)


def frontend_origins() -> list[str]:
    value = os.getenv("FRONTEND_ORIGINS", "http://127.0.0.1:5173,http://localhost:5173")
    origins = []
    for item in value.split(","):
        origin = item.strip().rstrip("/")
        url = urlsplit(origin)
        if (url.scheme not in {"http", "https"} or not url.hostname or url.username
                or url.password or url.path or url.query or url.fragment or "*" in origin):
            raise ValueError("FRONTEND_ORIGINS requires comma-separated HTTP(S) origins")
        origins.append(origin)
    return origins
