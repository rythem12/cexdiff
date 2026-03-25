from dataclasses import dataclass


@dataclass(frozen=True)
class TickerDivergence:
    """Represents a single mark/index price divergence for one symbol."""
    exchange:    str    # "Binance" | "Bybit"
    symbol:      str    # e.g. "BTCUSDT"
    mark_price:  float
    index_price: float
    diff_pct:    float  # (mark - index) / index * 100
                        # positive → mark above index, negative → mark below
