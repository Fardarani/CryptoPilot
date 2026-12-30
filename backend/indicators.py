
import numpy as np
import pandas as pd


def calculate_indicators(candles):
    """
    Calculate technical indicators from OHLCV candle data.

    Input:
        candles: list of dictionaries containing
        open, high, low, close, volume

    Output:
        pandas DataFrame with calculated indicators
    """

    if not candles:
        raise ValueError("Candle data is empty.")

    df = pd.DataFrame(candles).copy()

    required_columns = ["high", "low", "close", "volume"]

    for column in required_columns:
        if column not in df.columns:
            raise ValueError(f"Missing required column: {column}")

        df[column] = pd.to_numeric(df[column], errors="coerce")

    if df[required_columns].isnull().any().any():
        raise ValueError("Candle data contains invalid values.")

    # Exponential Moving Averages
    df["EMA_20"] = df["close"].ewm(
        span=20,
        adjust=False
    ).mean()

    df["EMA_50"] = df["close"].ewm(
        span=50,
        adjust=False
    ).mean()

    df["EMA_200"] = df["close"].ewm(
        span=200,
        adjust=False
    ).mean()

    # Relative Strength Index (RSI 14)
    delta = df["close"].diff()

    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(
        alpha=1 / 14,
        adjust=False,
        min_periods=14
    ).mean()

    avg_loss = loss.ewm(
        alpha=1 / 14,
        adjust=False,
        min_periods=14
    ).mean()

    rs = avg_gain / avg_loss

    df["RSI_14"] = 100 - (100 / (1 + rs))

    df.loc[
        (avg_loss == 0) & (avg_gain > 0),
        "RSI_14"
    ] = 100

    df.loc[
        (avg_gain == 0) & (avg_loss > 0),
        "RSI_14"
    ] = 0

    # MACD (12, 26, 9)
    ema_12 = df["close"].ewm(
        span=12,
        adjust=False
    ).mean()

    ema_26 = df["close"].ewm(
        span=26,
        adjust=False
    ).mean()

    df["MACD"] = ema_12 - ema_26

    df["MACD_SIGNAL"] = df["MACD"].ewm(
        span=9,
        adjust=False
    ).mean()

    df["MACD_HIST"] = (
        df["MACD"] - df["MACD_SIGNAL"]
    )

    # Average True Range (ATR 14)
    previous_close = df["close"].shift(1)

    true_range = pd.concat(
        [
            df["high"] - df["low"],
            (df["high"] - previous_close).abs(),
            (df["low"] - previous_close).abs()
        ],
        axis=1
    ).max(axis=1)

    df["ATR_14"] = true_range.ewm(
        alpha=1 / 14,
        adjust=False,
        min_periods=14
    ).mean()

    return df
