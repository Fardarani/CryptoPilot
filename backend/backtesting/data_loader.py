
import time
import httpx


BINANCE_API = "https://api.binance.com/api/v3"

ALLOWED_SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]

INTERVALS = {
    "4h": 4 * 60 * 60 * 1000,
    "1d": 24 * 60 * 60 * 1000,
}

MAX_LIMIT = 1000


async def fetch_historical_klines(
    symbol: str,
    interval: str,
    start_time: int,
    end_time: int | None = None,
    limit: int = MAX_LIMIT,
) -> list[dict]:
    """
    دریافت کندل‌های تاریخی بسته‌شده از Binance.

    start_time و end_time بر حسب Unix timestamp میلی‌ثانیه هستند.
    """

    if symbol not in ALLOWED_SYMBOLS:
        raise ValueError(f"Unsupported symbol: {symbol}")

    if interval not in INTERVALS:
        raise ValueError(f"Unsupported interval: {interval}")

    if not isinstance(start_time, int) or start_time < 0:
        raise ValueError("start_time must be a positive timestamp in milliseconds")

    if end_time is None:
        end_time = int(time.time() * 1000)

    if not isinstance(end_time, int) or end_time <= start_time:
        raise ValueError("end_time must be greater than start_time")

    if not 1 <= limit <= MAX_LIMIT:
        raise ValueError(f"limit must be between 1 and {MAX_LIMIT}")

    interval_ms = INTERVALS[interval]

    all_candles = []
    current_start = start_time

    async with httpx.AsyncClient(timeout=30.0) as client:

        while current_start < end_time:

            params = {
                "symbol": symbol,
                "interval": interval,
                "startTime": current_start,
                "endTime": end_time,
                "limit": limit,
            }

            try:
                response = await client.get(
                    f"{BINANCE_API}/klines",
                    params=params,
                )
                response.raise_for_status()
                batch = response.json()

            except (httpx.HTTPError, ValueError) as error:
                raise RuntimeError(
                    f"Binance historical data error: {error}"
                ) from error

            if not batch:
                break

            for candle in batch:
                all_candles.append({
                    "open_time": int(candle[0]),
                    "open": float(candle[1]),
                    "high": float(candle[2]),
                    "low": float(candle[3]),
                    "close": float(candle[4]),
                    "volume": float(candle[5]),
                    "close_time": int(candle[6]),
                    "quote_volume": float(candle[7]),
                })

            last_open_time = int(batch[-1][0])
            next_start = last_open_time + interval_ms

            if next_start <= current_start:
                raise RuntimeError(
                    "Pagination stopped: timestamp did not advance"
                )

            current_start = next_start

            if len(batch) < limit:
                break

    # حذف کندل‌های تکراری و مرتب‌سازی زمانی
    unique_candles = {
        candle["open_time"]: candle
        for candle in all_candles
    }

    sorted_candles = sorted(
        unique_candles.values(),
        key=lambda candle: candle["open_time"],
    )

    # فقط کندل‌هایی که کاملاً بسته شده‌اند
    now_ms = int(time.time() * 1000)

    closed_candles = [
        candle
        for candle in sorted_candles
        if candle["close_time"] < now_ms
        and candle["close_time"] <= end_time
    ]

    return closed_candles
