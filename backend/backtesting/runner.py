import asyncio
import json
import time
from collections import Counter, defaultdict

from backtesting.data_loader import fetch_historical_klines
from backtesting.engine import generate_backtest_signals
from backtesting.trade_simulator import simulate_trades

FOUR_YEARS_MS = 1461 * 24 * 60 * 60 * 1000

SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]

INITIAL_CAPITAL = 50.0
RISK_PER_TRADE = 0.01
FEE_RATE = 0.001
SLIPPAGE_RATE = 0.0005


def split_historical_data(candles):
    total = len(candles)

    if total < 5:
        raise ValueError("Not enough historical candles for splitting")

    train_end = int(total * 0.60)
    validation_end = int(total * 0.80)

    return {
        "DEVELOPMENT": candles[:train_end],
        "VALIDATION": candles[train_end:validation_end],
        "TEST": candles[validation_end:],
    }


def filter_segment_signals(signals, segment_candles):
    segment_open_times = {
        candle["open_time"]
        for candle in segment_candles
    }

    filtered = []

    for signal in signals:
        signal_time = signal["signal_candle_open_time"]

        if signal_time not in segment_open_times:
            continue

        if signal["action"] == "BUY":
            if signal["entry_time"] not in segment_open_times:
                continue

        filtered.append(signal)

    return filtered


def get_rsi_group(value):
    if value is None:
        return "UNKNOWN"

    if value < 50:
        return "RSI < 50"

    if value <= 70:
        return "50 <= RSI <= 70"

    return "RSI > 70"


def get_score_group(value):
    if value is None:
        return "UNKNOWN"

    return str(value)


def get_volume_group(signal):
    reasons = signal.get("reasons", [])

    if "4H volume confirmation" in reasons:
        return "Volume confirmed"

    return "Volume not confirmed"


def analyze_trade_groups(trades, signals):
    signals_by_entry = {
        signal["entry_time"]: signal
        for signal in signals
        if signal["action"] == "BUY"
        and signal.get("entry_time") is not None
    }

    dimensions = {
        "RSI": lambda s: get_rsi_group(s.get("rsi_14")),
        "Entry score": lambda s: get_score_group(
            s.get("entry_score")
        ),
        "Total score": lambda s: get_score_group(
            s.get("total_score")
        ),
        "Volume": get_volume_group,
    }

    grouped = {
        name: defaultdict(list)
        for name in dimensions
    }

    unmatched = 0

    for trade in trades:
        signal = signals_by_entry.get(trade.get("entry_time"))

        if signal is None:
            unmatched += 1
            continue

        for dimension, classifier in dimensions.items():
            group_name = classifier(signal)
            grouped[dimension][group_name].append(trade)

    print("\nENTRY CONDITION ANALYSIS")
    print("-" * 60)

    print(f"Closed trades: {len(trades)}")
    print(f"Matched trades: {len(trades) - unmatched}")
    print(f"Unmatched trades: {unmatched}")

    for dimension, groups in grouped.items():
        print(f"\n{dimension}")

        if not groups:
            print("  No matched trades")
            continue

        for group_name in sorted(groups):
            group_trades = groups[group_name]

            count = len(group_trades)

            wins = sum(
                float(t.get("net_pnl", 0.0)) > 0
                for t in group_trades
            )

            total_pnl = sum(
                float(t.get("net_pnl", 0.0))
                for t in group_trades
            )

            r_values = []

            for trade in group_trades:
                risk = float(trade.get("risk_amount", 0.0))
                pnl = float(trade.get("net_pnl", 0.0))

                if risk > 0:
                    r_values.append(pnl / risk)

            average_r = (
                sum(r_values) / len(r_values)
                if r_values
                else 0.0
            )

            win_rate = wins / count * 100 if count else 0.0

            print(
                f"  {group_name}: "
                f"Trades={count}, "
                f"Wins={wins}, "
                f"WinRate={win_rate:.1f}%, "
                f"NetPnL={total_pnl:.4f}, "
                f"AvgR={average_r:.3f}"
            )


def print_entry_diagnostics(diagnostics):
    """Print BUY signal acceptance and rejection diagnostics."""
    print("\nBUY ENTRY DIAGNOSTICS")
    print("-" * 60)

    diagnostic_labels = [
        ("buy_signals", "BUY signals received"),
        ("scheduled_buy_signals", "BUY signals with valid entry time"),
        ("invalid_entry_time", "Rejected: invalid entry time"),
        ("entry_time_not_found", "Rejected: entry candle not found"),
        ("opened", "Trades successfully opened"),
        ("skipped_position_open", "Skipped: another position was open"),
        (
            "skipped_duplicate_entry_time",
            "Skipped: duplicate BUY at same entry time",
        ),
        ("invalid_atr", "Rejected: invalid ATR"),
        ("invalid_entry_price", "Rejected: invalid entry price"),
        ("invalid_stop_loss", "Rejected: invalid stop loss"),
        ("invalid_risk_per_unit", "Rejected: invalid risk per unit"),
        ("invalid_quantity", "Rejected: invalid position quantity"),
        ("insufficient_cash", "Rejected: insufficient cash"),
    ]

    for key, label in diagnostic_labels:
        print(f"  {label}: {diagnostics.get(key, 0)}")



def format_trade_value(key, value):
    """Format trade timestamps and nested event data for readable logs."""
    if value is None:
        return "None"

    if (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and (key.endswith("_time") or key in {"time", "timestamp"})
    ):
        # Backtesting timestamps are Unix milliseconds.
        try:
            return time.strftime(
                "%Y-%m-%d %H:%M:%S UTC",
                time.gmtime(float(value) / 1000),
            )
        except (OverflowError, OSError, ValueError):
            return str(value)

    if isinstance(value, (dict, list, tuple)):
        return json.dumps(value, ensure_ascii=False, default=str)

    if isinstance(value, float):
        return f"{value:.8f}"

    return str(value)


def print_closed_trade_details(trades):
    """Print every stored field for each closed trade without changing trading logic."""
    print("\nCLOSED TRADE DETAILS")
    print("=" * 80)

    if not trades:
        print("No closed trades in this segment.")
        return

    print(f"Total closed trades: {len(trades)}")

    preferred_order = [
        "trade_id",
        "symbol",
        "entry_time",
        "exit_time",
        "entry_price",
        "exit_price",
        "quantity",
        "net_pnl",
        "risk_amount",
        "r_multiple",
        "fees",
        "entry_fee",
        "exit_fee",
        "exit_reason",
        "status",
        "events",
        "exit_events",
    ]

    for index, trade in enumerate(trades, start=1):
        print("\n" + "-" * 80)
        print(f"TRADE #{index}")

        if not isinstance(trade, dict):
            print(format_trade_value("trade", trade))
            continue

        printed_keys = set()

        for key in preferred_order:
            if key in trade:
                print(f"  {key}: {format_trade_value(key, trade[key])}")
                printed_keys.add(key)

        remaining_keys = sorted(
            key for key in trade.keys()
            if key not in printed_keys
        )

        for key in remaining_keys:
            print(f"  {key}: {format_trade_value(key, trade[key])}")

    print("\n" + "=" * 80)

def run_segment_backtest(
    segment_name,
    segment_candles,
    all_signals,
):
    if not segment_candles:
        raise ValueError(f"{segment_name}: Empty candle segment")

    segment_signals = filter_segment_signals(
        signals=all_signals,
        segment_candles=segment_candles,
    )

    action_counts = Counter(
        signal["action"]
        for signal in segment_signals
    )

    trend_counts = Counter(
        signal["trend"]
        for signal in segment_signals
    )

    start_date = time.strftime(
        "%Y-%m-%d",
        time.gmtime(segment_candles[0]["open_time"] / 1000),
    )

    end_date = time.strftime(
        "%Y-%m-%d",
        time.gmtime(segment_candles[-1]["close_time"] / 1000),
    )

    print(f"  Period: {start_date} to {end_date}")
    print(f"  Action distribution: {dict(action_counts)}")
    print(f"  Trend distribution: {dict(trend_counts)}")

    result = simulate_trades(
        signals=segment_signals,
        four_hour_candles=segment_candles,
        initial_capital=INITIAL_CAPITAL,
        risk_per_trade=RISK_PER_TRADE,
        fee_rate=FEE_RATE,
        slippage_rate=SLIPPAGE_RATE,
    )

    print_entry_diagnostics(result["diagnostics"])

    if segment_name == "TEST":
        print_closed_trade_details(result["trades"])

        analyze_trade_groups(
            trades=result["trades"],
            signals=segment_signals,
        )

    return {
        "segment": segment_name,
        "start_time": segment_candles[0]["open_time"],
        "end_time": segment_candles[-1]["close_time"],
        "candle_count": len(segment_candles),
        "signal_count": len(segment_signals),
        "buy_signal_count": sum(
            signal["action"] == "BUY"
            for signal in segment_signals
        ),
        "metrics": result["metrics"],
        "trade_count": len(result["trades"]),
        "trades": result["trades"],
        "diagnostics": result["diagnostics"],
        "settings": result["settings"],
    }


async def run_symbol_backtest(symbol):
    print(f"\nDownloading historical data for {symbol}...")

    end_time = int(time.time() * 1000)
    start_time = end_time - FOUR_YEARS_MS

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

    print(
        f"{symbol} | "
        f"Daily candles: {len(daily_candles)} | "
        f"4H candles: {len(four_hour_candles)}"
    )

    if len(four_hour_candles) < 200:
        raise ValueError(
            f"{symbol}: Insufficient 4H historical data"
        )

    print(f"{symbol}: Generating historical signals...")

    all_signals = generate_backtest_signals(
        daily_candles=daily_candles,
        four_hour_candles=four_hour_candles,
        symbol=symbol,
    )

    if not all_signals:
        raise ValueError(
            f"{symbol}: No historical signals generated"
        )

    segments = split_historical_data(four_hour_candles)

    symbol_results = {}

    for segment_name, segment_candles in segments.items():
        print(
            f"\n{symbol}: Running {segment_name} "
            f"({len(segment_candles)} candles)..."
        )

        segment_result = run_segment_backtest(
            segment_name=segment_name,
            segment_candles=segment_candles,
            all_signals=all_signals,
        )

        symbol_results[segment_name] = segment_result

    return {
        "symbol": symbol,
        "daily_candle_count": len(daily_candles),
        "four_hour_candle_count": len(four_hour_candles),
        "generated_signal_count": len(all_signals),
        "segments": symbol_results,
    }


async def main():
    print("=" * 60)
    print("CryptoPilot Historical Backtesting")
    print("=" * 60)

    results = {}

    for symbol in SYMBOLS:
        results[symbol] = await run_symbol_backtest(symbol)

    print("\n" + "=" * 60)
    print("BACKTEST RESULTS")
    print("=" * 60)

    for symbol, symbol_result in results.items():
        print(f"\n{symbol}")

        for segment_name, segment in symbol_result["segments"].items():
            print(f"\n  {segment_name}")
            print(f"  Candles: {segment['candle_count']}")
            print(f"  Signals: {segment['signal_count']}")
            print(f"  BUY signals: {segment['buy_signal_count']}")
            print(f"  Closed trades: {segment['trade_count']}")

            metrics = segment["metrics"]

            print(
                f"  Return: {metrics['total_return'] * 100:.2f}%"
            )
            print(
                f"  Win rate: {metrics['win_rate'] * 100:.2f}%"
            )

            profit_factor = metrics["profit_factor"]
            profit_factor_text = (
                "N/A"
                if profit_factor is None
                else f"{profit_factor:.3f}"
            )

            print(f"  Profit factor: {profit_factor_text}")
            print(
                f"  Max drawdown: "
                f"{metrics['maximum_drawdown'] * 100:.2f}%"
            )
            print(
                f"  Average R: {metrics['average_r']:.3f}"
            )
            print(
                f"  Expectancy: {metrics['expectancy']:.4f}"
            )

    print("\nBacktesting completed.")


if __name__ == "__main__":
    import contextlib
    import traceback
    from datetime import datetime
    from pathlib import Path

    log_dir = Path(__file__).resolve().parent / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)

    log_file = log_dir / (
        f"backtest_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    )

    try:
        with log_file.open("w", encoding="utf-8") as file:
            with contextlib.redirect_stdout(file):
                with contextlib.redirect_stderr(file):
                    print("Starting CryptoPilot backtest...")
                    print(f"Log file: {log_file}")
                    asyncio.run(main())

    except Exception:
        with log_file.open("a", encoding="utf-8") as file:
            traceback.print_exc(file=file)

    print(f"\nBacktest log saved to:\n{log_file}")
