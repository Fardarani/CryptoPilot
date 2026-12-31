
import asyncio
import time

from backtesting.data_loader import fetch_historical_klines
from backtesting.engine import generate_backtest_signals


SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]

TWO_YEARS_MS = 730 * 24 * 60 * 60 * 1000


async def test_symbol(symbol):

    end_time = int(time.time() * 1000)
    start_time = end_time - TWO_YEARS_MS

    print(f"\nTesting {symbol}...")

    daily_candles = await fetch_historical_klines(
        symbol=symbol,
        interval="1d",
        start_time=start_time,
        end_time=end_time,
    )

    four_hour_candles = await fetch_historical_klines(
        symbol=symbol,
        interval="4h",
        start_time=start_time,
        end_time=end_time,
    )

    signals = generate_backtest_signals(
        daily_candles=daily_candles,
        four_hour_candles=four_hour_candles,
        symbol=symbol,
    )

    assert signals, f"{symbol}: No historical signals generated"

    # Check symbol consistency.
    assert all(
        signal["symbol"] == symbol
        for signal in signals
    ), f"{symbol}: Incorrect symbol in signals"

    # Check chronological order.
    signal_times = [
        signal["signal_time"]
        for signal in signals
    ]

    assert signal_times == sorted(signal_times), (
        f"{symbol}: Signals are not chronological"
    )

    # Check that signals are based on closed candles.
    now_ms = int(time.time() * 1000)

    assert all(
        signal["signal_time"] < now_ms
        for signal in signals
    ), f"{symbol}: Unclosed candle used"

    # Check score boundaries.
    assert all(
        0 <= signal["daily_score"] <= 4
        and 0 <= signal["entry_score"] <= 6
        and 0 <= signal["total_score"] <= 10
        for signal in signals
    ), f"{symbol}: Invalid score"

    # Check BUY entry prices.
    buy_signals = [
        signal for signal in signals
        if signal["action"] == "BUY"
    ]

    assert all(
        signal["entry_price"] is not None
        and signal["entry_price"] > 0
        and signal["entry_time"] is not None
        and signal["entry_time"] > signal["signal_time"]
        for signal in buy_signals
    ), f"{symbol}: Invalid BUY entry"

    # Check allowed actions.
    allowed_actions = {"BUY", "HOLD", "NO TRADE"}

    assert all(
        signal["action"] in allowed_actions
        for signal in signals
    ), f"{symbol}: Unknown action"

    print(
        f"{symbol} | "
        f"Signals: {len(signals)} | "
        f"BUY: {len(buy_signals)} | "
        f"PASSED"
    )


async def main():

    print("Starting Backtesting Engine Tests")

    for symbol in SYMBOLS:
        await test_symbol(symbol)

    print("\nAll Backtesting Engine Tests PASSED.")


if __name__ == "__main__":
    asyncio.run(main())
