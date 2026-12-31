
def evaluate_signal(
    daily_data,
    four_hour_data,
    previous_macd_histogram,
    average_volume_20
):
    """
    Evaluate a trading opportunity using the approved CryptoPilot strategy.

    daily_data and four_hour_data:
        Responses from /api/analysis/indicators

    previous_macd_histogram:
        MACD histogram of the previous closed 4H candle.

    average_volume_20:
        Average volume of the 20 closed 4H candles
        preceding the latest closed candle.
    """

    # Extract market data
    daily_close = daily_data["last_candle"]["close"]
    daily = daily_data["indicators"]

    close = four_hour_data["last_candle"]["close"]
    volume = four_hour_data["last_candle"]["volume"]
    indicators = four_hour_data["indicators"]

    # --------------------------------------------------
    # 1. Daily trend detection
    # --------------------------------------------------

    bullish = (
        daily_close > daily["EMA_200"]
        and daily["EMA_20"] > daily["EMA_50"]
        and daily["EMA_50"] > daily["EMA_200"]
    )

    bearish = (
        daily_close < daily["EMA_200"]
        and daily["EMA_20"] < daily["EMA_50"]
        and daily["EMA_50"] < daily["EMA_200"]
    )

    if bullish:
        trend = "BULLISH"
    elif bearish:
        trend = "BEARISH"
    else:
        trend = "NEUTRAL"

    # Daily score: maximum 4
    daily_score = 0

    if daily_close > daily["EMA_200"]:
        daily_score += 1

    if daily["EMA_20"] > daily["EMA_50"]:
        daily_score += 1

    if daily["EMA_50"] > daily["EMA_200"]:
        daily_score += 1

    if daily["RSI_14"] > 50:
        daily_score += 1

    # --------------------------------------------------
    # 2. Four-hour entry conditions
    # --------------------------------------------------

    entry_score = 0
    reasons = []

    # Price structure: 2 points
    structure_confirmed = (
        close > indicators["EMA_200"]
        and indicators["EMA_20"] > indicators["EMA_50"]
    )

    if structure_confirmed:
        entry_score += 2
        reasons.append("4H price structure confirmed")

    # RSI: 1 point
    rsi_confirmed = (
        50 <= indicators["RSI_14"] <= 70
    )

    if rsi_confirmed:
        entry_score += 1
        reasons.append("4H RSI is within the approved range")

    # MACD: 2 points
    macd_confirmed = (
        indicators["MACD"] > indicators["MACD_SIGNAL"]
        and indicators["MACD_HIST"] > 0
        and indicators["MACD_HIST"] > previous_macd_histogram
    )

    if macd_confirmed:
        entry_score += 2
        reasons.append("4H MACD confirmation")

    # Volume: 1 point
    volume_confirmed = (
        average_volume_20 > 0
        and volume > 1.2 * average_volume_20
    )

    if volume_confirmed:
        entry_score += 1
        reasons.append("4H volume confirmation")

    # --------------------------------------------------
    # 3. Final score and confidence
    # --------------------------------------------------

    total_score = daily_score + entry_score

    if total_score >= 9:
        confidence = "HIGH"
    elif total_score == 8:
        confidence = "MEDIUM"
    elif total_score >= 6:
        confidence = "LOW"
    else:
        confidence = None

    # --------------------------------------------------
    # 4. Final decision
    # --------------------------------------------------

    mandatory_conditions = (
        structure_confirmed and macd_confirmed
    )

    exit_confirmed = (
        trend == "BEARISH"
        or (
            indicators["MACD"] < indicators["MACD_SIGNAL"]
            and indicators["RSI_14"] < 45
        )
    )

    if exit_confirmed:
        action = "SELL"
        reasons.append("Long exit conditions satisfied")

    elif (
        trend == "BULLISH"
        and mandatory_conditions
        and entry_score >= 5
        and total_score >= 8
    ):
        action = "BUY"
        reasons.append("All mandatory entry conditions satisfied")

    elif total_score >= 6:
        action = "HOLD"
        reasons.append("Entry conditions are not fully satisfied")

    else:
        action = "NO TRADE"
        reasons.append("Insufficient strategy score")

    if trend != "BULLISH" and action not in {"SELL"}:
        action = "NO TRADE"
        reasons.append("Daily trend is not bullish")

    return {
        "trend": trend,
        "action": action,
        "daily_score": daily_score,
        "entry_score": entry_score,
        "total_score": total_score,
        "confidence": confidence,
        "mandatory_conditions": mandatory_conditions,
        "exit_confirmed": exit_confirmed,
        "reasons": reasons
    }
