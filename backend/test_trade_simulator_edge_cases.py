
import unittest

from backend.backtesting.trade_simulator import simulate_trades


class TestTradeSimulatorEdgeCases(unittest.TestCase):

    def setUp(self):
        self.candles = [
            {
                "open_time": 1000,
                "close_time": 2000,
                "open": 100.0,
                "high": 100.0,
                "low": 100.0,
                "close": 100.0,
            },
            {
                "open_time": 2000,
                "close_time": 3000,
                "open": 100.0,
                "high": 150.0,
                "low": 100.0,
                "close": 140.0,
            },
        ]

        self.buy_signal = {
            "symbol": "BTCUSDT",
            "action": "BUY",
            "signal_time": 2000,
            "entry_time": 2000,
            "atr_14": 10.0,
            "trend": "BULLISH",
        }

    def test_tp1_and_tp2_in_same_candle(self):
        """
        If one candle reaches both TP1 and TP2,
        only TP1 should execute in that candle.
        """

        result = simulate_trades(
            signals=[self.buy_signal],
            four_hour_candles=self.candles,
        )

        self.assertEqual(len(result["trades"]), 1)

        trade = result["trades"][0]

        event_types = [
            event["type"]
            for event in trade["events"]
        ]

        self.assertIn("TP1", event_types)
        self.assertNotIn("TP2", event_types)

        self.assertTrue(trade["tp1_hit"])

        tp1_event = next(
            event for event in trade["events"]
            if event["type"] == "TP1"
        )

        self.assertAlmostEqual(
            tp1_event["quantity"],
            trade["quantity"] * 0.5,
            places=8,
        )

    def test_pending_emergency_exit_on_last_candle(self):
        """
        If an emergency exit is scheduled at the
        last candle close, preserve its reason.
        """

        bearish_signal = {
            "symbol": "BTCUSDT",
            "action": "HOLD",
            "signal_time": 3000,
            "trend": "BEARISH",
        }

        candles = [
            {
                "open_time": 1000,
                "close_time": 2000,
                "open": 100.0,
                "high": 100.0,
                "low": 100.0,
                "close": 100.0,
            },
            {
                "open_time": 2000,
                "close_time": 3000,
                "open": 100.0,
                "high": 105.0,
                "low": 99.0,
                "close": 102.0,
            },
        ]

        result = simulate_trades(
            signals=[
                self.buy_signal,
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

        self.assertNotIn(
            "END_OF_DATA",
            event_types,
        )

        self.assertEqual(
            trade["exit_time"],
            3000,
        )


if __name__ == "__main__":
    unittest.main()
