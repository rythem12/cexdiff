"""
InlineKeyboardMarkup 빌더 모음.
콜백 데이터 형식: "action:value" 또는 "action:value:extra"
포맷 헬퍼는 utils.py에서 공유 — 중복 정의 없음.
"""
from typing import List

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from utils import fmt_duration, fmt_interval


# ── 메인 메뉴 ─────────────────────────────────────────────────────────────────

def main_menu_keyboard(monitoring_active: bool) -> InlineKeyboardMarkup:
    if monitoring_active:
        toggle_label = "⏸ 일시정지"
        toggle_cb    = "toggle:pause"
    else:
        toggle_label = "▶️ 재개"
        toggle_cb    = "toggle:resume"

    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("⚙️ 설정",       callback_data="menu:settings"),
            InlineKeyboardButton("🚫 블랙리스트",  callback_data="menu:blacklist"),
        ],
        [
            InlineKeyboardButton(toggle_label,     callback_data=toggle_cb),
            InlineKeyboardButton("📊 통계",         callback_data="menu:stats"),
        ],
        [
            InlineKeyboardButton("🔄 즉시 스캔",   callback_data="action:force_scan"),
        ],
    ])


# ── 설정 패널 ─────────────────────────────────────────────────────────────────

def settings_keyboard(
    threshold:     float,
    cooldown:      int,
    scan_interval: int,
    binance_on:    bool,
    bybit_on:      bool,
) -> InlineKeyboardMarkup:

    preset_thresholds = [1.0, 1.5, 2.0, 3.0, 5.0]
    t_row = [
        InlineKeyboardButton(
            f"{'✅ ' if t == threshold else ''}{t}%",
            callback_data=f"set:threshold:{t}",
        )
        for t in preset_thresholds
    ]

    cooldown_opts = [(900, "15분"), (1800, "30분"), (3600, "1시간"), (7200, "2시간"), (14400, "4시간")]
    c_row = [
        InlineKeyboardButton(
            f"{'✅ ' if cooldown == s else ''}{lbl}",
            callback_data=f"set:cooldown:{s}",
        )
        for s, lbl in cooldown_opts
    ]

    interval_opts = [(10, "10초"), (30, "30초"), (60, "1분"), (120, "2분"), (300, "5분")]
    i_row = [
        InlineKeyboardButton(
            f"{'✅ ' if scan_interval == s else ''}{lbl}",
            callback_data=f"set:interval:{s}",
        )
        for s, lbl in interval_opts
    ]

    exchange_row = [
        InlineKeyboardButton(
            f"{'✅' if binance_on else '❌'} 바이낸스",
            callback_data="toggle:binance",
        ),
        InlineKeyboardButton(
            f"{'✅' if bybit_on else '❌'} 바이비트",
            callback_data="toggle:bybit",
        ),
    ]

    return InlineKeyboardMarkup([
        [InlineKeyboardButton(
            f"📊 괴리 임계값: {threshold}%  (현재)",
            callback_data="noop",
        )],
        t_row,
        [InlineKeyboardButton("✏️ 직접 입력", callback_data="input:threshold")],
        [InlineKeyboardButton(
            f"⏱ 쿨다운: {fmt_duration(cooldown)}  (현재)",
            callback_data="noop",
        )],
        c_row,
        [InlineKeyboardButton(
            f"🔄 스캔 주기: {fmt_interval(scan_interval)}  (현재)",
            callback_data="noop",
        )],
        i_row,
        [InlineKeyboardButton("✏️ 직접 입력 (초)", callback_data="input:interval")],
        exchange_row,
        [InlineKeyboardButton("🔙 뒤로", callback_data="menu:main")],
    ])


# ── 블랙리스트 패널 ────────────────────────────────────────────────────────────

def blacklist_keyboard(blacklist: List[str], page: int = 0) -> InlineKeyboardMarkup:
    PAGE_SIZE  = 6
    start      = page * PAGE_SIZE
    end        = start + PAGE_SIZE
    page_items = blacklist[start:end]

    rows = []
    rows.append([InlineKeyboardButton("➕ 심볼 추가", callback_data="input:blacklist_add")])

    if not blacklist:
        rows.append([InlineKeyboardButton("— 목록이 비어있습니다 —", callback_data="noop")])
    else:
        for sym in page_items:
            rows.append([
                InlineKeyboardButton(f"🚫 {sym}", callback_data="noop"),
                InlineKeyboardButton("❌ 제거",   callback_data=f"bl:remove:{sym}"),
            ])

    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton("◀️ 이전", callback_data=f"bl:page:{page - 1}"))
    if end < len(blacklist):
        nav.append(InlineKeyboardButton("다음 ▶️", callback_data=f"bl:page:{page + 1}"))
    if nav:
        rows.append(nav)

    if blacklist:
        rows.append([InlineKeyboardButton("🗑 전체 삭제", callback_data="bl:clear_confirm")])
    rows.append([InlineKeyboardButton("🔙 뒤로", callback_data="menu:main")])

    return InlineKeyboardMarkup(rows)


def confirm_clear_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ 네, 전체 삭제", callback_data="bl:clear_do"),
        InlineKeyboardButton("❌ 취소",           callback_data="menu:blacklist"),
    ]])


def alert_actions_keyboard(symbol: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[
        InlineKeyboardButton(f"🚫 {symbol} 블랙리스트", callback_data=f"alert_bl:{symbol}"),
        InlineKeyboardButton("⚙️ 설정",                  callback_data="menu:settings"),
    ]])
