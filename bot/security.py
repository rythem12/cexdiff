"""
Authorization middleware.
Every handler that touches bot state must be decorated with @authorized_only.
Unknown users receive silent rejection — no confirmation that the bot exists.
"""
import functools
import logging
from typing import Callable

from telegram import Update
from telegram.ext import ContextTypes

from config import AUTHORIZED_UID

logger = logging.getLogger(__name__)


def authorized_only(func: Callable) -> Callable:
    """Decorator: silently drops any update not from AUTHORIZED_UID."""
    @functools.wraps(func)
    async def wrapper(
        update: Update,
        context: ContextTypes.DEFAULT_TYPE,
        *args,
        **kwargs,
    ):
        user = update.effective_user
        uid  = user.id if user else None

        if uid != AUTHORIZED_UID:
            logger.warning(
                "Unauthorized access | user_id=%s | handler=%s",
                uid, func.__name__,
            )
            # Silent drop — do NOT reply; that would confirm the bot's existence
            return

        return await func(update, context, *args, **kwargs)

    return wrapper
