"""
알림 메시지 포맷 및 전송.
개별 알림(≤ MAX_ALERTS_PER_SCAN) 또는 요약 테이블(초과 시) 방식.
"""
import logging
from datetime import datetime
from typing import List

from telegram import Bot
from telegram.constants import ParseMode

from exchanges import TickerDivergence
from bot.keyboards import alert_actions_keyboard
from config import MAX_ALERTS_PER_SCAN

logger = logging.getLogger(__name__)

_EXCHANGE_FLAG = {
    "Binance": "🟡",
    "Bybit":   "🟠",
}


def _price_fmt(p: float) -> str:
    """가격 크기에 맞게 소수점 자동 결정."""
    if p >= 1000:
        return f"{p:,.2f}"
    if p >= 1:
        return f"{p:.4f}"
    return f"{p:.6f}"


def _severity(abs_diff: float) -> str:
    if abs_diff >= 5:
        return "🔴 극도 위험"
    if abs_diff >= 3:
        return "🟠 높음"
    return "🟡 보통"


def _direction(diff_pct: float) -> str:
    if diff_pct > 0:
        return "마크 > 인덱스 (롱 편향)"
    return "마크 < 인덱스 (숏 편향)"


def fmt_single(t: TickerDivergence) -> str:
    now      = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    flag     = _EXCHANGE_FLAG.get(t.exchange, "🔵")
    sign     = "+" if t.diff_pct > 0 else ""
    arrow    = "⬆️" if t.diff_pct > 0 else "⬇️"
    severity = _severity(abs(t.diff_pct))

    return (
        f"🚨 <b>가격 괴리 알림</b>\n\n"
        f"🕒 {now}\n"
        f"{flag} 거래소: <b>{t.exchange}</b>\n"
        f"📌 심볼: <code>{t.symbol}</code>\n\n"
        f"마크가격:   <code>{_price_fmt(t.mark_price)}</code>\n"
        f"인덱스가격: <code>{_price_fmt(t.index_price)}</code>\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"차이: <b>{sign}{t.diff_pct:.4f}% {arrow}</b>\n"
        f"방향: {_direction(t.diff_pct)}\n"
        f"등급: {severity}"
    )


def fmt_summary(alerts: List[TickerDivergence]) -> str:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    sorted_alerts = sorted(alerts, key=lambda x: abs(x.diff_pct), reverse=True)

    # <pre> 블록 내 헤더는 영문 사용 — 한글은 2바이트 폭으로 정렬이 깨짐
    lines = [
        f"🚨 <b>대량 괴리 알림</b> — {len(alerts)}개 심볼",
        f"🕒 {now}\n",
        "<pre>",
        f"{'Exchange':<9} {'Symbol':<14} {'Diff%':>8}",
        "─" * 33,
    ]
    for t in sorted_alerts:
        sign = "+" if t.diff_pct > 0 else ""
        lines.append(f"{t.exchange:<9} {t.symbol:<14} {sign}{t.diff_pct:>7.3f}%")
    lines.append("</pre>")
    return "\n".join(lines)


async def send_alerts(bot: Bot, chat_id: int, alerts: List[TickerDivergence]) -> None:
    """
    - 8개 이하 → 심볼별 개별 메시지
    - 8개 초과 → 요약 테이블 1개 메시지
    """
    if not alerts:
        return

    if len(alerts) > MAX_ALERTS_PER_SCAN:
        try:
            await bot.send_message(
                chat_id=chat_id,
                text=fmt_summary(alerts),
                parse_mode=ParseMode.HTML,
                disable_web_page_preview=True,
            )
        except Exception as e:
            logger.error("요약 메시지 전송 실패: %s", e)
        return

    for t in alerts:
        try:
            await bot.send_message(
                chat_id=chat_id,
                text=fmt_single(t),
                parse_mode=ParseMode.HTML,
                disable_web_page_preview=True,
                reply_markup=alert_actions_keyboard(t.symbol),
            )
        except Exception as e:
            logger.error("[%s] %s 알림 전송 실패: %s", t.exchange, t.symbol, e)
