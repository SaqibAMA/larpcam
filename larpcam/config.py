import os


def required(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"{name} is not set. See README.md.")
    return value


DATABASE_URL = required("DATABASE_URL")
BASE_URL = required("BASE_URL").rstrip("/")
SESSION_SECRET = required("SESSION_SECRET")
GOOGLE_CLIENT_ID = required("GOOGLE_CLIENT_ID")
GOOGLE_CLIENT_SECRET = required("GOOGLE_CLIENT_SECRET")
PAPER_ALLOWED = os.getenv("LARP_MODE", "debug") != "live"
TOTAL_DAILY = int(os.getenv("TOTAL_DAILY", "200"))
IMAGE_PROVIDER = os.getenv("IMAGE_PROVIDER", "openai")
IMAGE_MODEL = os.getenv("IMAGE_MODEL", "gpt-image-2.6-flare")
IMAGE_QUALITY = os.getenv("IMAGE_QUALITY", "low")
