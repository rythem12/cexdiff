"""
PTB JobQueue에 등록되는 백그라운드 주기 작업.
main.py에서 등록, handlers.py에서 재스케줄 시 동일 함수 참조.
"""
import logging

import aiohttp
from telegram.ext import ContextTypes

from config import AUTHORIZED_UID
from monitor import scan_all
from bot.alerts import send_alerts

logger = logging.getLogger(__name__)


async def scan_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    JobQueue가 scan_interval 초마다 호출.
    영구 HTTP 세션을 bot_data에서 가져와 scan_all에 전달.
    """
    state:   object               = context.application.bot_data["state"]
    session: aiohttp.ClientSession = context.application.bot_data["http_session"]

    if not state.monitoring_active:
        return

    try:
        alerts = await scan_all(state, session)
        if alerts:
            await send_alerts(context.bot, AUTHORIZED_UID, alerts)
    except Exception as e:
        logger.error("scan_job 처리되지 않은 예외: %s", e, exc_info=True)
