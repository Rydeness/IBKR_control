import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# Paths
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "news.db"

# API Keys
NEWSAPI_KEY = os.getenv("NEWSAPI_KEY", "")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_IDS = [
    cid.strip() for cid in os.getenv("TELEGRAM_CHAT_IDS", os.getenv("TELEGRAM_CHAT_ID", "")).split(",")
    if cid.strip()
]

# Groq (free tier: 30 RPM, Llama 3.3 70B)
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
LLM_BATCH_SIZE = 10  # Articles per request

# Scan settings
SCAN_INTERVAL_MINUTES = 1440  # 24 hours
IMPACT_THRESHOLD = 7  # 1-10 scale, alert if >= this

# Dedup
TITLE_SIMILARITY_THRESHOLD = 0.85

# Rate limits
NEWSAPI_MAX_REQUESTS_PER_DAY = 100
REDDIT_REQUEST_DELAY = 2.0  # seconds between Reddit requests
