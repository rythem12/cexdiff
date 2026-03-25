"""
Bybit Linear Perpetuals — 마크가격 / 인덱스가격 조회.
Endpoint: GET https://api.bybit.com/v5/market/tickers?category=linear
cursor 기반 페이지네이션으로 모든 심볼 수집 (limit=1000씩).
"""
import asyncio
import logging
from typing import Any, Dict, List

import aiohttp

from .base import TickerDivergence

logger = logging.getLogger(__name__)

_BASE    = "https://api.bybit.com"
_TIMEOUT = aiohttp.ClientTimeout(total=10)


async def fetch_bybit(session: aiohttp.ClientSession) -> List[TickerDivergence]:
    url     = f"{_BASE}/v5/market/tickers"
    cursor  = ""
    results: List[TickerDivergence] = []

    while True:
        params: Dict[str, Any] = {"category": "linear", "limit": 1000}
        if cursor:
            params["cursor"] = cursor

        try:
            async with session.get(url, params=params, timeout=_TIMEOUT) as resp:
                resp.raise_for_status()
                data = await resp.json(content_type=None)
        except aiohttp.ClientResponseError as e:
            logger.error("[Bybit] HTTP %s: %s", e.status, e.message)
            break
        except asyncio.TimeoutError:
            logger.warning("[Bybit] 요청 타임아웃")
            break
        except Exception as e:
            logger.error("[Bybit] 예기치 못한 오류: %s", e)
            break

        if data.get("retCode") != 0:
            logger.warning("[Bybit] API 오류: %s", data.get("retMsg"))
            break

        result_block = data.get("result", {})
        for item in result_block.get("list", []):
            try:
                mark  = float(item.get("markPrice")  or 0)
                index = float(item.get("indexPrice") or 0)
                if mark <= 0 or index <= 0:
                    continue
                results.append(TickerDivergence(
                    exchange="Bybit",
                    symbol=item["symbol"],
                    mark_price=mark,
                    index_price=index,
                    diff_pct=(mark - index) / index * 100,
                ))
            except (KeyError, ValueError, TypeError):
                continue

        # 다음 페이지 커서가 없으면 종료
        cursor = result_block.get("nextPageCursor", "")
        if not cursor:
            break

    logger.debug("[Bybit] %d개 티커 수신", len(results))
    return results
