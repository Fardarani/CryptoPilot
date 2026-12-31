
import unittest

from backend.backtesting.trade_simulator import simulate_trades


FOUR_HOURS_MS = 14_400_000


def make_candle(index, open_price, high, low, close):
    open_time = index * FOUR_HOURS_MS

    return {
        "open_time": open_time,
        "close_time": open_time + FOUR_HOURS_MS - 1,
        "open": open_price,
        "high": high,
        "low": low,
        "close": close,
    }


def make_buy_signal():
    return {
        "symbol": "BTCUSDT",
        "action": "BUY",
        "signal_time": FOUR_HOURS_MS - 1,
        "entry_time": FOUR_HOURS_MS,
        "atr_14": 10.0,
        "trend": "BULLISH",
    }


class TestTradeSimulator(unittest.TestCase):

    def test_stop_loss(self):
        """The position should close when stop loss is reached."""

        candles = [
            make_candle(0, 100, 105, 95, 100),
            make_candle(1, 100, 110, 84, 90),
        ]

        result = simulate_trades(
            signals=[make_buy_signal()],
            four_hour_candles=candles,
        )

        self.assertEqual(len(result["trades"]), 1)

        trade = result["trades"][0]

        self.assertEqual(
            trade["events"][-1]["type"],
            "STOP_LOSS",
        )

        self.assertLess(trade["net_pnl"], 0)

        self.assertLess(
            result["final_equity"],
            result["initial_capital"],
        )

        self.assertLessEqual(
            trade["risk_amount"],
            0.50,
        )

        print("STOP LOSS TEST PASSED")

    def test_tp1_and_breakeven_stop(self):
        """TP1 should close half and activate breakeven stop."""

        candles = [
            make_candle(0, 100, 105, 95, 100),
            make_candle(1, 100, 131, 90, 125),
            make_candle(2, 100, 105, 99, 101),
        ]

        result = simulate_trades(
            signals=[make_buy_signal()],
            four_hour_candles=candles,
        )

        self.assertEqual(len(result["trades"]), 1)

        trade = result["trades"][0]

        event_types = [
            event["type"]
            for event in trade["events"]
        ]

        self.assertIn("TP1", event_types)
        self.assertIn("BREAKEVEN_STOP", event_types)

        self.assertTrue(trade["tp1_hit"])

        self.assertAlmostEqual(
            trade["remaining_quantity"],
            0.0,
        )

        print("TP1 AND BREAKEVEN TEST PASSED")

    def test_tp1_and_tp2(self):
        """TP1 and TP2 should execute on separate candles."""

        candles = [
            make_candle(0, 100, 105, 95, 100),
            make_candle(1, 100, 150, 90, 145),
            make_candle(2, 145, 150, 140, 148),
        ]

        result = simulate_trades(
            signals=[make_buy_signal()],
            four_hour_candles=candles,
        )

        self.assertEqual(len(result["trades"]), 1)

        trade = result["trades"][0]

        event_types = [
            event["type"]
            for event in trade["events"]
        ]

        self.assertIn("TP1", event_types)
        self.assertIn("TP2", event_types)

        self.assertLess(
            event_types.index("TP1"),
            event_types.index("TP2"),
        )

        self.assertAlmostEqual(
            trade["remaining_quantity"],
            0.0,
        )

        self.assertGreater(trade["net_pnl"], 0)

        print("TP1 AND TP2 TEST PASSED")

    def test_daily_bearish_exit(self):
        """A bearish daily trend should trigger exit next candle."""

        candles = [
            make_candle(0, 100, 105, 95, 100),
            make_candle(1, 100, 110, 95, 105),
            make_candle(2, 95, 100, 90, 96),
        ]

        bearish_signal = {
            "symbol": "BTCUSDT",
            "action": "HOLD",
            "signal_time": 2 * FOUR_HOURS_MS - 1,
            "trend": "BEARISH",
        }

        result = simulate_trades(
            signals=[
                make_buy_signal(),
                bearish_signal,
            ],
            four_hour_candles=candles,
        )

        self.assertEqual(len(result["trades"]), 1)

        trade = result["trades"][0]

        event_types = [
            event["type"]
            for event in trade["events"]
        ]

        self.assertIn(
            "DAILY_TREND_EXIT",
            event_types,
        )

        print("DAILY BEARISH EXIT TEST PASSED")

    def test_stop_loss_priority_over_tp1(self):
        """Stop loss must take priority if SL and TP1 occur in one candle."""

        candles = [
            make_candle(0, 100, 105, 95, 100),
            make_candle(1, 100, 135, 80, 100),
        ]

        result = simulate_trades(
            signals=[make_buy_signal()],
            four_hour_candles=candles,
        )

        self.assertEqual(len(result["trades"]), 1)

        trade = result["trades"][0]

        event_types = [
            event["type"]
            for event in trade["events"]
        ]

        self.assertIn("STOP_LOSS", event_types)
        self.assertNotIn("TP1", event_types)

        print("STOP LOSS PRIORITY TEST PASSED")

    def test_macd_rsi_exit(self):
        """MACD and RSI exit conditions should execute next candle."""

        candles = [
            make_candle(0, 100, 105, 95, 100),
            make_candle(1, 100, 110, 95, 105),
            make_candle(2, 102, 105, 100, 103),
        ]

        exit_signal = {
            "symbol": "BTCUSDT",
            "action": "HOLD",
            "signal_time": 2 * FOUR_HOURS_MS - 1,
            "trend": "BULLISH",
            "macd": 10.0,
            "macd_signal": 12.0,
            "rsi_14": 40.0,
        }

        result = simulate_trades(
            signals=[
                make_buy_signal(),
                exit_signal,
            ],
            four_hour_candles=candles,
        )

        self.assertEqual(len(result["trades"]), 1)

        trade = result["trades"][0]

        event_types = [
            event["type"]
            for event in trade["events"]
        ]

        self.assertIn(
            "MACD_RSI_EXIT",
            event_types,
        )

        print("MACD RSI EXIT TEST PASSED")


if __name__ == "__main__":
    unittest.main(verbosity=2)
