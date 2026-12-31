
from strategy import evaluate_signal


def make_market_data(rsi_4h, volume, average_volume):
    daily_data = {
        "last_candle": {"close": 120},
        "indicators": {
            "EMA_20": 110,
            "EMA_50": 105,
            "EMA_200": 100,
            "RSI_14": 60,
        },
    }

    four_hour_data = {
        "last_candle": {
            "close": 120,
            "volume": volume,
        },
        "indicators": {
            "EMA_20": 110,
            "EMA_50": 105,
            "EMA_200": 100,
            "RSI_14": rsi_4h,
            "MACD": 10,
            "MACD_SIGNAL": 5,
            "MACD_HIST": 5,
        },
    }

    return daily_data, four_hour_data, average_volume


def test_entry_score_4_must_not_buy():
    daily, four_hour, average_volume = make_market_data(
        rsi_4h=75,
        volume=100,
        average_volume=100,
    )

    result = evaluate_signal(
        daily,
        four_hour,
        previous_macd_histogram=2,
        average_volume_20=average_volume,
    )

    assert result["entry_score"] == 4
    assert result["total_score"] == 8
    assert result["mandatory_conditions"] is True
    assert result["action"] == "HOLD"

    print("Entry score 4 rejection test: PASSED")


def test_entry_score_5_can_buy():
    daily, four_hour, average_volume = make_market_data(
        rsi_4h=60,
        volume=100,
        average_volume=100,
    )

    result = evaluate_signal(
        daily,
        four_hour,
        previous_macd_histogram=2,
        average_volume_20=average_volume,
    )

    assert result["entry_score"] == 5
    assert result["total_score"] == 9
    assert result["mandatory_conditions"] is True
    assert result["action"] == "BUY"

    print("Entry score 5 approval test: PASSED")


if __name__ == "__main__":
    test_entry_score_4_must_not_buy()
    test_entry_score_5_can_buy()
    print("All entry threshold tests passed successfully.")
