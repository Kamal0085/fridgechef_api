import os
from dotenv import load_dotenv

load_dotenv()

# Local SQLite file: no database server to install.
# SQLAlchemy also supports other databases (e.g. PostgreSQL) by changing DATABASE_URL.
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./fridgechef.db")
JWT_SECRET = os.getenv("JWT_SECRET", "change-me-in-env")
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "720"))

# AI (kept on the server only, never sent to the frontend)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
AI_TIMEOUT_SECONDS = float(os.getenv("AI_TIMEOUT_SECONDS", "10"))
AI_SCAN_TIMEOUT_SECONDS = float(os.getenv("AI_SCAN_TIMEOUT_SECONDS", "20"))  # photos take longer
MAX_IMAGE_MB = 5

# Monitoring / alerting
MONITOR_INTERVAL_SECONDS = int(os.getenv("MONITOR_INTERVAL_SECONDS", "15"))
ALERT_COOLDOWN_SECONDS = int(os.getenv("ALERT_COOLDOWN_SECONDS", "300"))

ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@fridgechef.app")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "Admin12345")
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
