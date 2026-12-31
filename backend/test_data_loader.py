
import asyncio
import time

from backtesting.data_loader import fetch_historical_klines


SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]
INTERVALS = ["4h", "1d"]

TWO_YEARS_MS = 730 * 24 * 60 * 60 * 1000


async def test_combination(symbol, interval):

    end_time = int(time.time() * 1000)
    start_time = end_time - TWO_YEARS_MS

    candles = await fetch_historical_klines(
        symbol=symbol,
        interval=interval,
        start_time=start_time,
        end_time=end_time,
    )

    if not candles:
        raise AssertionError(f"{symbol} {interval}: No data received")

    open_times = [c["open_time"] for c in candles]
    now_ms = int(time.time() * 1000)

    assert open_times == sorted(open_times), "Chronological order failed"

    assert len(open_times) == len(set(open_times)), "Duplicate candles found"

    assert all(
        c["close_time"] < now_ms for c in candles
    ), "Unclosed candle found"

    assert all(
        c["open_time"] >= start_time for c in candles
    ), "Candle before start_time found"

    assert all(
        c["close_time"] <= end_time for c in candles
    ), "Candle after end_time found"

    # حداقل تعداد مورد انتظار برای تقریباً دو سال
    expected_minimum = 4000 if interval == "4h" else 700

    assert len(candles) >= expected_minimum, (
        f"Insufficient data: {len(candles)} candles"
    )

    print(
        f"{symbol} | {interval} | "
        f"{len(candles)} candles | PASSED"
    )


async def main():

    print("Starting historical data tests...\n")

    for symbol in SYMBOLS:
        for interval in INTERVALS:
            await test_combination(symbol, interval)

    print("\nAll six historical data tests PASSED.")


if __name__ == "__main__":
    asyncio.run(main())
