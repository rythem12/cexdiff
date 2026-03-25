"""
Binance USDT-M Futures — 마크가격 / 인덱스가격 조회.
Endpoint: GET https://fapi.binance.com/fapi/v1/premiumIndex
전체 선물 심볼을 한 번에 반환 (페이지네이션 불필요).
"""
import asyncio
import logging
from typing import List

import aiohttp

from .base import TickerDivergence

logger = logging.getLogger(__name__)

_BASE    = "https://fapi.binance.com"
_TIMEOUT = aiohttp.ClientTimeout(total=10)


async def fetch_binance(session: aiohttp.ClientSession) -> List[TickerDivergence]:
    url = f"{_BASE}/fapi/v1/premiumIndex"
    try:
        async with session.get(url, timeout=_TIMEOUT) as resp:
            resp.raise_for_status()
            data: list = await resp.json()

        results: List[TickerDivergence] = []
        for item in data:
            try:
                mark  = float(item["markPrice"])
                index = float(item["indexPrice"])
                if mark <= 0 or index <= 0:
                    continue
                results.append(TickerDivergence(
                    exchange="Binance",
                    symbol=item["symbol"],
                    mark_price=mark,
                    index_price=index,
                    diff_pct=(mark - index) / index * 100,
                ))
            except (KeyError, ValueError, TypeError):
                continue

        logger.debug("[Binance] %d개 티커 수신", len(results))
        return results

    except aiohttp.ClientResponseError as e:
        logger.error("[Binance] HTTP %s: %s", e.status, e.message)
    except asyncio.TimeoutError:
        logger.warning("[Binance] 요청 타임아웃")
    except Exception as e:
        logger.error("[Binance] 예기치 못한 오류: %s", e)
    return []
