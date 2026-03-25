"""
진입점.
- PTB Application 빌드 및 핸들러 등록
- post_init: 영구 HTTP 세션 생성 (스캔마다 재사용)
- post_shutdown: 세션 정상 종료
- JobQueue로 백그라운드 스캐너 등록

실행:
    python main.py               # 포그라운드 (개발)
    ./run.sh                     # 백그라운드 watchdog (운영)
    ./install_service.sh         # macOS LaunchAgent 서비스 등록
"""
import logging
import sys

import aiohttp
from telegram.ext import (
    Application,
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    MessageHandler,
    filters,
)

from config import BOT_TOKEN, AUTHORIZED_UID, LOG_FILE, SCAN_JOB_NAME
from state import AppState
from jobs import scan_job
from bot.handlers import cmd_start, cmd_menu, cmd_status, handle_callback, handle_text


# ── 로깅 설정 ─────────────────────────────────────────────────────────────────

def _setup_logging() -> None:
    fmt = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    logging.basicConfig(
        level=logging.INFO,
        format=fmt,
        handlers=[
            logging.FileHandler(LOG_FILE, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )
    for noisy in ("httpx", "httpcore", "telegram", "apscheduler"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


# ── HTTP 세션 생명주기 (PTB 훅) ───────────────────────────────────────────────

async def _post_init(app: Application) -> None:
    """봇 초기화 직후 — 영구 HTTP 세션을 한 번만 생성."""
    connector = aiohttp.TCPConnector(limit=20, ttl_dns_cache=300)
    session   = aiohttp.ClientSession(
        connector=connector,
        headers={"User-Agent": "price-divergence-bot/2.0"},
    )
    app.bot_data["http_session"] = session
    logging.getLogger(__name__).info("HTTP 세션 초기화 완료")


async def _post_shutdown(app: Application) -> None:
    """봇 종료 시 — 세션을 정상적으로 닫아 리소스 해제."""
    session: aiohttp.ClientSession = app.bot_data.get("http_session")
    if session and not session.closed:
        await session.close()
    logging.getLogger(__name__).info("HTTP 세션 종료")


# ── 진입점 ────────────────────────────────────────────────────────────────────

def main() -> None:
    _setup_logging()
    logger = logging.getLogger(__name__)

    state = AppState()
    logger.info(
        "봇 시작 | UID=%d | 임계값=%.2f%% | 스캔주기=%ds",
        AUTHORIZED_UID, state.threshold, state.scan_interval,
    )

    app = (
        ApplicationBuilder()
        .token(BOT_TOKEN)
        .post_init(_post_init)
        .post_shutdown(_post_shutdown)
        .build()
    )

    # 공유 상태
    app.bot_data["state"]         = state
    app.bot_data["scan_callback"] = scan_job  # handlers.py의 재스케줄에서 참조

    # 커맨드 핸들러
    app.add_handler(CommandHandler("start",  cmd_start))
    app.add_handler(CommandHandler("menu",   cmd_menu))
    app.add_handler(CommandHandler("status", cmd_status))

    # 인라인 키보드 콜백
    app.add_handler(CallbackQueryHandler(handle_callback))

    # 자유 텍스트 — PTB 레벨에서도 UID 필터링 (이중 보안)
    app.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND & filters.User(user_id=AUTHORIZED_UID),
        handle_text,
    ))

    # 백그라운드 스캐너 (10초 후 첫 실행)
    app.job_queue.run_repeating(
        scan_job,
        interval=state.scan_interval,
        first=10,
        name=SCAN_JOB_NAME,
    )

    logger.info("폴링 시작. 종료: Ctrl+C")
    app.run_polling(
        drop_pending_updates=True,
        allowed_updates=["message", "callback_query"],
    )


if __name__ == "__main__":
    main()
