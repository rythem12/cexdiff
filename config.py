"""
Central configuration — loads from .env, never hardcodes secrets.
"""
import os
from dotenv import load_dotenv

load_dotenv()

# ── Secrets ──────────────────────────────────────────────────────────────────
_token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
_uid   = os.environ.get("AUTHORIZED_UID", "")

if not _token:
    raise RuntimeError("TELEGRAM_BOT_TOKEN not set in .env")
if not _uid:
    raise RuntimeError("AUTHORIZED_UID not set in .env")

BOT_TOKEN:       str = _token
AUTHORIZED_UID:  int = int(_uid)

# ── File paths ────────────────────────────────────────────────────────────────
STATE_FILE: str = os.getenv("STATE_FILE", "state.json")
LOG_FILE:   str = os.getenv("LOG_FILE",   "bot.log")

# ── Defaults (overridden by persisted state) ──────────────────────────────────
DEFAULT_THRESHOLD:       float = 2.0    # %
DEFAULT_COOLDOWN:        int   = 1800   # seconds (30 min)
DEFAULT_SCAN_INTERVAL:   int   = 30     # seconds
MAX_ALERTS_PER_SCAN:     int   = 8      # above this, send a summary instead
SCAN_JOB_NAME:           str   = "scanner"  # PTB JobQueue job name
