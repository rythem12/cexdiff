"""
핵심 스캔 엔진.
외부에서 주입받은 영구 aiohttp.ClientSession으로 거래소 티커를 수집하고,
임계값 / 블랙리스트 / 쿨다운 기준으로 필터링한 괴리 목록을 반환.
"""
import asyncio
import logging
from typing import List

import aiohttp

from exchanges import fetch_binance, fetch_bybit, TickerDivergence
from state import AppState

logger = logging.getLogger(__name__)


async def scan_all(
    state: AppState,
    session: aiohttp.ClientSession,
) -> List[TickerDivergence]:
    """
    반환 조건:
      - |diff_pct| >= state.threshold
      - 블랙리스트에 없음
      - 쿨다운이 만료된 심볼
    호출 시 쿨다운 설정 및 알림 카운터 증가.
    """
    blacklist = {s.upper() for s in state.blacklist}
    threshold = state.threshold
    fire: List[TickerDivergence] = []

    tasks = []
    if state.binance_enabled:
        tasks.append(fetch_binance(session))
    if state.bybit_enabled:
        tasks.append(fetch_bybit(session))

    if not tasks:
        logger.warning("scan_all: 모든 거래소가 비활성화됨")
        return []

    raw = await asyncio.gather(*tasks, return_exceptions=True)

    all_tickers: List[TickerDivergence] = []
    for r in raw:
        if isinstance(r, list):
            all_tickers.extend(r)
        elif isinstance(r, Exception):
            logger.error("거래소 fetch 예외: %s", r)

    for ticker in all_tickers:
        if ticker.symbol.upper() in blacklist:
            continue
        if abs(ticker.diff_pct) < threshold:
            continue
        if state.is_in_cooldown(ticker.exchange, ticker.symbol):
            continue
        state.set_cooldown(ticker.exchange, ticker.symbol)
        fire.append(ticker)

    if fire:
        state.increment_alerts(len(fire))

    logger.info(
        "스캔 완료: 전체 %d개 | 임계값 초과 %d개 | 신규 알림 %d개",
        len(all_tickers),
        sum(1 for t in all_tickers if abs(t.diff_pct) >= threshold),
        len(fire),
    )
    return fire
