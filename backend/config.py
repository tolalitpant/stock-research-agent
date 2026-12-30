import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
# Optional: set STOCK_AGENT_ENV to keep your .env file somewhere else.
load_dotenv(os.getenv("STOCK_AGENT_ENV") or ROOT / ".env", override=False)

GNEWS_API_KEY = os.getenv("GNEWS_API_KEY", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
DB_PATH = ROOT / "alerts.db"
