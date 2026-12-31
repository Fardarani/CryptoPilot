
from strategy import evaluate_signal


def make_daily_data():
    return {
        "last_candle": {
            "close": 110.0
        },
        "indicators": {
            "EMA_20": 108.0,
            "EMA_50": 105.0,
            "EMA_200": 100.0,
            "RSI_14": 60.0
        }
    }


def make_four_hour_data():
    return {
        "last_candle": {
            "close": 110.0,
            "volume": 150.0
        },
        "indicators": {
            "EMA_20": 108.0,
            "EMA_50": 105.0,
            "EMA_200": 100.0,
            "RSI_14": 60.0,
            "MACD": 2.0,
            "MACD_SIGNAL": 1.5,
            "MACD_HIST": 0.8,
            "ATR_14": 2.0
        }
    }


def test_buy_signal():
    result = evaluate_signal(
        make_daily_data(),
        make_four_hour_data(),
        previous_macd_histogram=0.5,
        average_volume_20=100.0
    )

    assert result["action"] == "BUY"
    assert result["daily_score"] == 4
    assert result["entry_score"] == 6
    assert result["total_score"] == 10
    assert result["confidence"] == "HIGH"

    print("BUY test: PASSED")


def test_hold_signal():
    four_hour = make_four_hour_data()

    # MACD confirmation is deliberately disabled.
    four_hour["indicators"]["MACD_HIST"] = 0.2
    four_hour["indicators"]["MACD"] = 1.0
    four_hour["indicators"]["MACD_SIGNAL"] = 1.5

    # Volume confirmation is also disabled.
    four_hour["last_candle"]["volume"] = 100.0

    result = evaluate_signal(
        make_daily_data(),
        four_hour,
        previous_macd_histogram=0.1,
        average_volume_20=100.0
    )

    assert result["action"] == "HOLD"
    assert result["total_score"] == 7

    print("HOLD test: PASSED")


def test_no_trade_signal():
    daily = make_daily_data()

    # Daily trend is no longer bullish.
    daily["last_candle"]["close"] = 90.0

    result = evaluate_signal(
        daily,
        make_four_hour_data(),
        previous_macd_histogram=0.5,
        average_volume_20=100.0
    )

    assert result["action"] == "NO TRADE"

    print("NO TRADE test: PASSED")


if __name__ == "__main__":
    test_buy_signal()
    test_hold_signal()
    test_no_trade_signal()

    print("\nAll strategy tests passed successfully.")
