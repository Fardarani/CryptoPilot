
import time
import numpy as np
import pandas as pd

try:
    from indicators import calculate_indicators
    from strategy import evaluate_signal
except ModuleNotFoundError:
    from backend.indicators import calculate_indicators
    from backend.strategy import evaluate_signal


def _prepare_candles(candles, name):
    """Validate, sort and remove no data silently."""

    if not candles:
        raise ValueError(f"{name} candle data is empty.")

    df = pd.DataFrame(candles).copy()

    required = [
        "open_time",
        "close_time",
        "open",
        "high",
        "low",
        "close",
        "volume",
    ]

    missing = [column for column in required if column not in df.columns]

    if missing:
        raise ValueError(
            f"{name} data is missing columns: {missing}"
        )

    for column in required:
        df[column] = pd.to_numeric(
            df[column],
            errors="coerce"
        )

    if df[required].isnull().any().any():
        raise ValueError(
            f"{name} data contains invalid values."
        )

    df = df.sort_values("open_time").reset_index(drop=True)

    if df["open_time"].duplicated().any():
        raise ValueError(
            f"{name} data contains duplicate candles."
        )

    # Only use fully closed candles.
    now_ms = int(time.time() * 1000)

    df = df[
        df["close_time"] < now_ms
    ].reset_index(drop=True)

    return df


def _valid_values(row, columns):
    """Check that required indicator values are finite."""

    for column in columns:
        value = row.get(column)

        if value is None or not np.isfinite(value):
            return False

    return True


def _build_market_data(row):
    """Convert an indicator row to the strategy input format."""

    indicator_names = [
        "EMA_20",
        "EMA_50",
        "EMA_200",
        "RSI_14",
        "MACD",
        "MACD_SIGNAL",
        "MACD_HIST",
        "ATR_14",
    ]

    return {
        "last_candle": {
            "open_time": int(row["open_time"]),
            "close_time": int(row["close_time"]),
            "close": float(row["close"]),
            "volume": float(row["volume"]),
        },
        "indicators": {
            name: float(row[name])
            for name in indicator_names
        },
    }


def generate_backtest_signals(
    daily_candles,
    four_hour_candles,
    symbol=None,
):
    """
    Generate historical strategy signals without look-ahead bias.

    The strategy is evaluated after each closed 4H candle.

    Only the latest daily candle that has already closed
    by that 4H candle's close time is used.

    BUY entry price is the Open of the next 4H candle.
    """

    # --------------------------------------------------
    # 1. Prepare historical data
    # --------------------------------------------------

    daily_df = _prepare_candles(
        daily_candles,
        "Daily"
    )

    four_hour_df = _prepare_candles(
        four_hour_candles,
        "4H"
    )

    if len(daily_df) < 200:
        raise ValueError(
            "At least 200 daily candles are required."
        )

    if len(four_hour_df) < 200:
        raise ValueError(
            "At least 200 four-hour candles are required."
        )

    # --------------------------------------------------
    # 2. Calculate indicators
    # --------------------------------------------------

    daily_df = calculate_indicators(
        daily_df.to_dict("records")
    )

    four_hour_df = calculate_indicators(
        four_hour_df.to_dict("records")
    )

    # Average volume of the previous 20 candles.
    four_hour_df["average_volume_20"] = (
        four_hour_df["volume"]
        .rolling(window=20)
        .mean()
        .shift(1)
    )

    # Previous candle's MACD histogram.
    four_hour_df["previous_macd_histogram"] = (
        four_hour_df["MACD_HIST"].shift(1)
    )

    # --------------------------------------------------
    # 3. Prepare daily candle lookup
    # --------------------------------------------------

    daily_close_times = (
        daily_df["close_time"].to_numpy()
    )

    daily_indicator_columns = [
        "EMA_20",
        "EMA_50",
        "EMA_200",
        "RSI_14",
    ]

    four_hour_indicator_columns = [
        "EMA_20",
        "EMA_50",
        "EMA_200",
        "RSI_14",
        "MACD",
        "MACD_SIGNAL",
        "MACD_HIST",
        "ATR_14",
    ]

    results = []

    # --------------------------------------------------
    # 4. Evaluate each closed 4H candle
    # --------------------------------------------------

    for i in range(len(four_hour_df) - 1):

        current_4h = four_hour_df.iloc[i]
        next_4h = four_hour_df.iloc[i + 1]

        signal_close_time = int(
            current_4h["close_time"]
        )

        # Find the latest daily candle already closed
        # at the time of this 4H signal.
        daily_index = (
            np.searchsorted(
                daily_close_times,
                signal_close_time,
                side="right",
            ) - 1
        )

        if daily_index < 0:
            continue

        current_daily = daily_df.iloc[daily_index]

        # Ensure sufficient indicator history.
        if not _valid_values(
            current_daily,
            daily_indicator_columns
        ):
            continue

        if not _valid_values(
            current_4h,
            four_hour_indicator_columns
        ):
            continue

        previous_histogram = (
            current_4h["previous_macd_histogram"]
        )

        average_volume = (
            current_4h["average_volume_20"]
        )

        if not np.isfinite(previous_histogram):
            continue

        if not np.isfinite(average_volume):
            continue

        # Build inputs for the existing strategy.
        daily_data = _build_market_data(
            current_daily
        )

        four_hour_data = _build_market_data(
            current_4h
        )

        # --------------------------------------------------
        # 5. Evaluate the approved strategy
        # --------------------------------------------------

        signal = evaluate_signal(
            daily_data=daily_data,
            four_hour_data=four_hour_data,
            previous_macd_histogram=float(
                previous_histogram
            ),
            average_volume_20=float(
                average_volume
            ),
        )

        # --------------------------------------------------
                # --------------------------------------------------
        # 6. Record signal and next-candle entry
        # --------------------------------------------------

        result = {
            "signal_time": signal_close_time,
            "signal_candle_open_time": int(
                current_4h["open_time"]
            ),
            "symbol": symbol,
            "action": signal["action"],
            "trend": signal["trend"],
            "daily_score": signal["daily_score"],
            "entry_score": signal["entry_score"],
            "total_score": signal["total_score"],
            "confidence": signal["confidence"],
            "atr_14": float(current_4h["ATR_14"]),
            "rsi_14": float(current_4h["RSI_14"]),
            "macd": float(current_4h["MACD"]),
            "macd_signal": float(current_4h["MACD_SIGNAL"]),
            "mandatory_conditions": signal[
                "mandatory_conditions"
            ],
            "reasons": signal["reasons"],
            "entry_time": None,
            "entry_price": None,
        }

        if signal["action"] == "BUY":
            result["entry_time"] = int(
                next_4h["open_time"]
            )
            result["entry_price"] = float(
                next_4h["open"]
            )

        results.append(result)

    return results
