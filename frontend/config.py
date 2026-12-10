import os

BACKEND_URL = os.getenv("BACKEND_URL", "http://backend:8000").rstrip("/")
HTTP_TIMEOUT = float(os.getenv("HTTP_TIMEOUT", "10"))
