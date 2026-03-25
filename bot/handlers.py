"""
텔레그램 커맨드 핸들러 및 콜백 쿼리 핸들러.
모든 핸들러에 @authorized_only 적용.
포맷 헬퍼는 utils.py 공유 — 중복 없음.
"""
import logging
from typing import Callable

from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from bot.security import authorized_only
from bot.keyboards import (
    main_menu_keyboard,
    settings_keyboard,
    blacklist_keyboard,
    confirm_clear_keyboard,
)
from config import SCAN_JOB_NAME
from state import AppState
from utils import fmt_duration, fmt_interval

logger = logging.getLogger(__name__)


# ── 공통 헬퍼 ─────────────────────────────────────────────────────────────────

def _state(context: ContextTypes.DEFAULT_TYPE) -> AppState:
    return context.application.bot_data["state"]


def _main_menu_text(state: AppState) -> str:
    status = "🟢 모니터링 중" if state.monitoring_active else "🔴 일시정지"
    exchanges = []
    if state.binance_enabled:
        exchanges.append("바이낸스")
    if state.bybit_enabled:
        exchanges.append("바이비트")
    exc_str = " + ".join(exchanges) or "없음 (모두 비활성화!)"

    return (
        "🤖 <b>가격 괴리 모니터</b>\n\n"
        f"상태:        {status}\n"
        f"임계값:      <code>{state.threshold}%</code>\n"
        f"쿨다운:      <code>{fmt_duration(state.cooldown_seconds)}</code>\n"
        f"스캔 주기:   <code>{state.scan_interval}초</code>\n"
        f"거래소:      <code>{exc_str}</code>\n"
        f"블랙리스트:  <code>{len(state.blacklist)}개 심볼</code>\n"
        f"총 알림:     <code>{state.total_alerts_sent}회</code>"
    )


def _reschedule_scanner(context: ContextTypes.DEFAULT_TYPE, interval: int) -> None:
    for job in context.application.job_queue.get_jobs_by_name(SCAN_JOB_NAME):
        job.schedule_removal()
    scan_cb: Callable = context.application.bot_data["scan_callback"]
    context.application.job_queue.run_repeating(
        scan_cb,
        interval=interval,
        first=interval,
        name=SCAN_JOB_NAME,
    )
    logger.info("스캐너 재스케줄: 주기=%d초", interval)


# ── 커맨드 핸들러 ──────────────────────────────────────────────────────────────

@authorized_only
async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    state = _state(context)
    await update.message.reply_text(
        _main_menu_text(state),
        parse_mode=ParseMode.HTML,
        reply_markup=main_menu_keyboard(state.monitoring_active),
        disable_web_page_preview=True,
    )


@authorized_only
async def cmd_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    state = _state(context)
    await update.message.reply_text(
        _main_menu_text(state),
        parse_mode=ParseMode.HTML,
        reply_markup=main_menu_keyboard(state.monitoring_active),
        disable_web_page_preview=True,
    )


@authorized_only
async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await cmd_menu(update, context)


# ── 자유 텍스트 입력 핸들러 ───────────────────────────────────────────────────

@authorized_only
async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """커스텀 값 입력 대기 중일 때 텍스트 처리."""
    state    = _state(context)
    user_id  = update.effective_user.id
    awaiting = state.get_awaiting(user_id)

    if not awaiting:
        return

    raw = update.message.text.strip()
    state.clear_awaiting(user_id)

    if awaiting == "threshold":
        try:
            val = float(raw)
            if not (0.05 <= val <= 50.0):
                raise ValueError("범위 초과")
            state.threshold = val
            await update.message.reply_text(
                f"✅ 임계값이 <code>{val}%</code>로 변경되었습니다.",
                parse_mode=ParseMode.HTML,
                reply_markup=settings_keyboard(
                    state.threshold, state.cooldown_seconds,
                    state.scan_interval, state.binance_enabled, state.bybit_enabled,
                ),
            )
        except ValueError:
            state.set_awaiting(user_id, "threshold")
            await update.message.reply_text(
                "❌ 올바르지 않은 값입니다.\n"
                "<code>0.05</code>에서 <code>50</code> 사이 숫자를 입력하세요.\n"
                "예: <code>2.5</code>",
                parse_mode=ParseMode.HTML,
            )

    elif awaiting == "interval":
        try:
            val = int(raw)
            if not (5 <= val <= 3600):
                raise ValueError("범위 초과")
            state.scan_interval = val
            _reschedule_scanner(context, val)
            await update.message.reply_text(
                f"✅ 스캔 주기가 <code>{val}초</code>로 변경되었습니다.",
                parse_mode=ParseMode.HTML,
                reply_markup=settings_keyboard(
                    state.threshold, state.cooldown_seconds,
                    state.scan_interval, state.binance_enabled, state.bybit_enabled,
                ),
            )
        except ValueError:
            state.set_awaiting(user_id, "interval")
            await update.message.reply_text(
                "❌ 올바르지 않은 값입니다.\n"
                "<code>5</code>에서 <code>3600</code> 사이 초를 입력하세요.\n"
                "예: <code>15</code>",
                parse_mode=ParseMode.HTML,
            )

    elif awaiting == "blacklist_add":
        symbol = raw.upper().replace("/", "").replace("-", "").replace(" ", "")
        if not symbol.isalnum():
            state.set_awaiting(user_id, "blacklist_add")
            await update.message.reply_text(
                "❌ 심볼은 영문+숫자만 가능합니다.\n예: <code>BTCUSDT</code>",
                parse_mode=ParseMode.HTML,
            )
            return
        added = state.add_to_blacklist(symbol)
        msg   = (f"✅ <code>{symbol}</code>이(가) 블랙리스트에 추가되었습니다." if added
                 else f"ℹ️ <code>{symbol}</code>은(는) 이미 블랙리스트에 있습니다.")
        await update.message.reply_text(
            msg,
            parse_mode=ParseMode.HTML,
            reply_markup=blacklist_keyboard(state.blacklist),
        )


# ── 콜백 쿼리 핸들러 ──────────────────────────────────────────────────────────

@authorized_only
async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    state = _state(context)
    data  = query.data or ""

    if data == "noop":
        return

    # ── 메뉴 이동 ─────────────────────────────────────────────────────────────
    if data == "menu:main":
        await query.edit_message_text(
            _main_menu_text(state),
            parse_mode=ParseMode.HTML,
            reply_markup=main_menu_keyboard(state.monitoring_active),
            disable_web_page_preview=True,
        )

    elif data == "menu:settings":
        await query.edit_message_text(
            "⚙️ <b>설정</b>\n\n버튼을 탭하면 즉시 적용됩니다.",
            parse_mode=ParseMode.HTML,
            reply_markup=settings_keyboard(
                state.threshold, state.cooldown_seconds,
                state.scan_interval, state.binance_enabled, state.bybit_enabled,
            ),
        )

    elif data == "menu:blacklist":
        bl  = state.blacklist
        cnt = len(bl)
        await query.edit_message_text(
            f"🚫 <b>블랙리스트</b> — {cnt}개 심볼 차단됨\n\n"
            "블랙리스트 심볼은 알림에서 완전히 제외됩니다.",
            parse_mode=ParseMode.HTML,
            reply_markup=blacklist_keyboard(bl),
        )

    elif data == "menu:stats":
        text = (
            "📊 <b>통계</b>\n\n"
            f"총 알림 발생:   <code>{state.total_alerts_sent}회</code>\n"
            f"임계값:         <code>{state.threshold}%</code>\n"
            f"쿨다운:         <code>{fmt_duration(state.cooldown_seconds)}</code>\n"
            f"블랙리스트:     <code>{len(state.blacklist)}개 심볼</code>\n"
            f"모니터링 상태:  <code>{'활성' if state.monitoring_active else '일시정지'}</code>\n"
            f"바이낸스:       <code>{'ON' if state.binance_enabled else 'OFF'}</code>\n"
            f"바이비트:       <code>{'ON' if state.bybit_enabled else 'OFF'}</code>"
        )
        await query.edit_message_text(
            text,
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🗑 카운터 초기화", callback_data="action:reset_counter"),
                InlineKeyboardButton("🔙 뒤로",          callback_data="menu:main"),
            ]]),
        )

    # ── 모니터링 토글 ──────────────────────────────────────────────────────────
    elif data in ("toggle:pause", "toggle:resume"):
        state.monitoring_active = (data == "toggle:resume")
        verb = "▶️ 재개되었습니다." if state.monitoring_active else "⏸ 일시정지되었습니다."
        await query.edit_message_text(
            f"모니터링이 {verb}\n\n{_main_menu_text(state)}",
            parse_mode=ParseMode.HTML,
            reply_markup=main_menu_keyboard(state.monitoring_active),
            disable_web_page_preview=True,
        )

    # ── 거래소 토글 ────────────────────────────────────────────────────────────
    elif data == "toggle:binance":
        state.binance_enabled = not state.binance_enabled
        await query.edit_message_reply_markup(
            reply_markup=settings_keyboard(
                state.threshold, state.cooldown_seconds,
                state.scan_interval, state.binance_enabled, state.bybit_enabled,
            )
        )

    elif data == "toggle:bybit":
        state.bybit_enabled = not state.bybit_enabled
        await query.edit_message_reply_markup(
            reply_markup=settings_keyboard(
                state.threshold, state.cooldown_seconds,
                state.scan_interval, state.binance_enabled, state.bybit_enabled,
            )
        )

    # ── 프리셋 설정 ────────────────────────────────────────────────────────────
    elif data.startswith("set:threshold:"):
        state.threshold = float(data.split(":")[2])
        await query.edit_message_reply_markup(
            reply_markup=settings_keyboard(
                state.threshold, state.cooldown_seconds,
                state.scan_interval, state.binance_enabled, state.bybit_enabled,
            )
        )

    elif data.startswith("set:cooldown:"):
        state.cooldown_seconds = int(data.split(":")[2])
        await query.edit_message_reply_markup(
            reply_markup=settings_keyboard(
                state.threshold, state.cooldown_seconds,
                state.scan_interval, state.binance_enabled, state.bybit_enabled,
            )
        )

    elif data.startswith("set:interval:"):
        val = int(data.split(":")[2])
        state.scan_interval = val
        _reschedule_scanner(context, val)
        await query.edit_message_reply_markup(
            reply_markup=settings_keyboard(
                state.threshold, state.cooldown_seconds,
                state.scan_interval, state.binance_enabled, state.bybit_enabled,
            )
        )

    # ── 직접 입력 프롬프트 ────────────────────────────────────────────────────
    elif data == "input:threshold":
        state.set_awaiting(query.from_user.id, "threshold")
        await query.message.reply_text(
            "✏️ 임계값을 입력하세요 (0.05 ~ 50%):\n예: <code>2.5</code>",
            parse_mode=ParseMode.HTML,
        )

    elif data == "input:interval":
        state.set_awaiting(query.from_user.id, "interval")
        await query.message.reply_text(
            "✏️ 스캔 주기를 초 단위로 입력하세요 (5 ~ 3600):\n예: <code>15</code>",
            parse_mode=ParseMode.HTML,
        )

    elif data == "input:blacklist_add":
        state.set_awaiting(query.from_user.id, "blacklist_add")
        await query.message.reply_text(
            "✏️ 블랙리스트에 추가할 심볼을 입력하세요:\n예: <code>BTCUSDT</code>",
            parse_mode=ParseMode.HTML,
        )

    # ── 블랙리스트 제거 ───────────────────────────────────────────────────────
    elif data.startswith("bl:remove:"):
        symbol = data.split(":", 2)[2]
        state.remove_from_blacklist(symbol)
        bl = state.blacklist
        await query.edit_message_text(
            f"🚫 <b>블랙리스트</b> — {len(bl)}개 심볼 차단됨",
            parse_mode=ParseMode.HTML,
            reply_markup=blacklist_keyboard(bl),
        )

    elif data.startswith("bl:page:"):
        page = int(data.split(":")[2])
        await query.edit_message_reply_markup(
            reply_markup=blacklist_keyboard(state.blacklist, page)
        )

    elif data == "bl:clear_confirm":
        await query.edit_message_text(
            "⚠️ <b>블랙리스트 전체 삭제</b>\n정말 모두 삭제하시겠습니까?",
            parse_mode=ParseMode.HTML,
            reply_markup=confirm_clear_keyboard(),
        )

    elif data == "bl:clear_do":
        state.clear_blacklist()
        await query.edit_message_text(
            "🗑 블랙리스트가 초기화되었습니다.",
            parse_mode=ParseMode.HTML,
            reply_markup=blacklist_keyboard([]),
        )

    # ── 알림 메시지에서 즉시 블랙리스트 추가 ─────────────────────────────────
    elif data.startswith("alert_bl:"):
        symbol = data.split(":", 1)[1]
        added  = state.add_to_blacklist(symbol)
        msg    = (f"✅ {symbol} 블랙리스트 추가 완료" if added
                  else f"ℹ️ {symbol} 이미 블랙리스트에 있음")
        await query.answer(msg, show_alert=True)
        try:
            await query.edit_message_reply_markup(reply_markup=None)
        except Exception:
            pass

    # ── 즉시 스캔 ─────────────────────────────────────────────────────────────
    elif data == "action:force_scan":
        if not state.monitoring_active:
            await query.answer("⏸ 모니터링이 일시정지 상태입니다.", show_alert=True)
            return
        await query.answer("🔄 즉시 스캔 중…")
        scan_cb: Callable = context.application.bot_data["scan_callback"]
        await scan_cb(context)

    # ── 알림 카운터 초기화 ────────────────────────────────────────────────────
    elif data == "action:reset_counter":
        state.reset_alerts()                      # 공개 메서드 사용
        await query.answer("카운터가 초기화되었습니다.")
        await query.edit_message_text(
            "📊 <b>통계</b>\n\n카운터가 0으로 초기화되었습니다.",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🔙 뒤로", callback_data="menu:main")
            ]]),
        )

    else:
        logger.warning("처리되지 않은 콜백: %r", data)
