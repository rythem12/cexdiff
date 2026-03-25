"""
Persistent application state backed by a JSON file.
In-memory cooldown tracking (not persisted across restarts intentionally).
"""
import json
import os
import time
import logging
from typing import Dict, List, Any

from config import STATE_FILE, DEFAULT_THRESHOLD, DEFAULT_COOLDOWN, DEFAULT_SCAN_INTERVAL

logger = logging.getLogger(__name__)

_DEFAULTS: Dict[str, Any] = {
    "threshold":        DEFAULT_THRESHOLD,
    "cooldown_seconds": DEFAULT_COOLDOWN,
    "scan_interval":    DEFAULT_SCAN_INTERVAL,
    "binance_enabled":  True,
    "bybit_enabled":    True,
    "blacklist":        [],
    "monitoring_active": True,
    "total_alerts_sent": 0,
}


class AppState:
    def __init__(self) -> None:
        self._data: Dict[str, Any] = {}
        self._cooldowns: Dict[str, float] = {}   # "Exchange:SYMBOL" -> timestamp
        self._awaiting:  Dict[int, str]   = {}   # user_id -> expected input type

        self._load()

    # ── Persistence ───────────────────────────────────────────────────────────

    def _load(self) -> None:
        if os.path.exists(STATE_FILE):
            try:
                with open(STATE_FILE, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                self._data = {**_DEFAULTS, **saved}
                logger.info("State loaded from %s", STATE_FILE)
            except Exception as e:
                logger.warning("Failed to load state (%s), using defaults.", e)
                self._data = dict(_DEFAULTS)
        else:
            self._data = dict(_DEFAULTS)
        self._save()

    def _save(self) -> None:
        try:
            with open(STATE_FILE, "w", encoding="utf-8") as f:
                json.dump(self._data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error("Failed to save state: %s", e)

    # ── Properties ────────────────────────────────────────────────────────────

    @property
    def threshold(self) -> float:
        return float(self._data["threshold"])

    @threshold.setter
    def threshold(self, v: float) -> None:
        self._data["threshold"] = round(float(v), 2)
        self._save()

    @property
    def cooldown_seconds(self) -> int:
        return int(self._data["cooldown_seconds"])

    @cooldown_seconds.setter
    def cooldown_seconds(self, v: int) -> None:
        self._data["cooldown_seconds"] = int(v)
        self._save()

    @property
    def scan_interval(self) -> int:
        return int(self._data["scan_interval"])

    @scan_interval.setter
    def scan_interval(self, v: int) -> None:
        self._data["scan_interval"] = int(v)
        self._save()

    @property
    def binance_enabled(self) -> bool:
        return bool(self._data["binance_enabled"])

    @binance_enabled.setter
    def binance_enabled(self, v: bool) -> None:
        self._data["binance_enabled"] = bool(v)
        self._save()

    @property
    def bybit_enabled(self) -> bool:
        return bool(self._data["bybit_enabled"])

    @bybit_enabled.setter
    def bybit_enabled(self, v: bool) -> None:
        self._data["bybit_enabled"] = bool(v)
        self._save()

    @property
    def blacklist(self) -> List[str]:
        return list(self._data.get("blacklist", []))

    def add_to_blacklist(self, symbol: str) -> bool:
        sym = symbol.upper().strip()
        if sym not in self._data["blacklist"]:
            self._data["blacklist"].append(sym)
            self._save()
            return True
        return False

    def remove_from_blacklist(self, symbol: str) -> bool:
        sym = symbol.upper().strip()
        if sym in self._data["blacklist"]:
            self._data["blacklist"].remove(sym)
            self._save()
            return True
        return False

    def clear_blacklist(self) -> None:
        self._data["blacklist"] = []
        self._save()

    @property
    def monitoring_active(self) -> bool:
        return bool(self._data["monitoring_active"])

    @monitoring_active.setter
    def monitoring_active(self, v: bool) -> None:
        self._data["monitoring_active"] = bool(v)
        self._save()

    @property
    def total_alerts_sent(self) -> int:
        return int(self._data.get("total_alerts_sent", 0))

    def increment_alerts(self, count: int = 1) -> None:
        self._data["total_alerts_sent"] = self.total_alerts_sent + count
        self._save()

    def reset_alerts(self) -> None:
        """알림 카운터를 0으로 초기화."""
        self._data["total_alerts_sent"] = 0
        self._save()

    # ── Cooldown (in-memory) ──────────────────────────────────────────────────

    def is_in_cooldown(self, exchange: str, symbol: str) -> bool:
        key = f"{exchange}:{symbol.upper()}"
        last = self._cooldowns.get(key, 0.0)
        return (time.monotonic() - last) < self.cooldown_seconds

    def set_cooldown(self, exchange: str, symbol: str) -> None:
        self._cooldowns[f"{exchange}:{symbol.upper()}"] = time.monotonic()

    def reset_cooldowns(self) -> None:
        self._cooldowns.clear()

    # ── Awaiting input (in-memory) ────────────────────────────────────────────

    def set_awaiting(self, user_id: int, what: str) -> None:
        self._awaiting[user_id] = what

    def get_awaiting(self, user_id: int) -> str:
        return self._awaiting.get(user_id, "")

    def clear_awaiting(self, user_id: int) -> None:
        self._awaiting.pop(user_id, None)
