
import math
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


def make_signal(entry_time, atr=10):
    return {
        "symbol": "BTCUSDT",
        "action": "BUY",
        "signal_time": entry_time - 1,
        "entry_time": entry_time,
        "atr_14": atr,
    }


class TestTradeSimulatorFinancial(unittest.TestCase):

    def run_simulation(
        self,
        candles,
        initial_capital=50.0,
        risk_per_trade=0.01,
        fee_rate=0.001,
        slippage_rate=0.0005,
        atr=10,
    ):
        signal = make_signal(
            candles[1]["open_time"],
            atr=atr,
        )

        return simulate_trades(
            signals=[signal],
            four_hour_candles=candles,
            initial_capital=initial_capital,
            risk_per_trade=risk_per_trade,
            fee_rate=fee_rate,
            slippage_rate=slippage_rate,
        )

    def test_position_risk_and_cash_limit(self):
        candles = [
            make_candle(0, 100, 101, 99, 100),
            make_candle(1, 100, 101, 99, 100),
        ]

        result = self.run_simulation(candles)

        self.assertEqual(len(result["trades"]), 1)

        trade = result["trades"][0]

        # Actual planned risk must not exceed 1% of capital.
        self.assertLessEqual(
            trade["risk_amount"],
            50.0 * 0.01 + 1e-10,
        )

        # Entry cost must not exceed available capital.
        entry_event = trade["events"][0]

        entry_cost = (
            entry_event["quantity"] * entry_event["price"]
            + entry_event["fee"]
        )

        self.assertLessEqual(
            entry_cost,
            50.0 + 1e-10,
        )

        self.assertGreater(entry_event["quantity"], 0)

    def test_breakeven_after_tp1_covers_transaction_costs(self):
        candles = [
            make_candle(0, 100, 101, 99, 100),
            make_candle(1, 100, 132, 90, 125),
        ]

        # Calculate the expected cost-adjusted breakeven level.
        entry_price = 100 * (1 + 0.0005)

        breakeven_stop = (
            entry_price * (1 + 0.001)
            / ((1 - 0.001) * (1 - 0.0005))
        )

        candles.append(
            make_candle(
                2,
                breakeven_stop + 0.2,
                breakeven_stop + 0.5,
                breakeven_stop - 0.1,
                breakeven_stop,
            )
        )

        result = self.run_simulation(candles)

        self.assertEqual(len(result["trades"]), 1)

        trade = result["trades"][0]

        event_types = [
            event["type"]
            for event in trade["events"]
        ]

        self.assertIn("TP1", event_types)
        self.assertIn("BREAKEVEN_STOP", event_types)

        breakeven_event = next(
            event
            for event in trade["events"]
            if event["type"] == "BREAKEVEN_STOP"
        )

        # Remaining half should be approximately break-even.
        self.assertGreaterEqual(
            breakeven_event["net_pnl"],
            -1e-9,
        )

    def test_open_position_value_includes_exit_costs(self):
        candles = [
            make_candle(0, 100, 101, 99, 100),
            make_candle(1, 100, 101, 90, 95),
            make_candle(2, 95, 96, 94, 95),
        ]

        result = self.run_simulation(candles)

        entry_event = result["trades"][0]["events"][0]

        quantity = entry_event["quantity"]
        close_price = candles[1]["close"]

        expected_position_value = (
            quantity
            * close_price
            * (1 - 0.0005)
            * (1 - 0.001)
        )

        equity_point = result["equity_curve"][1]

        self.assertAlmostEqual(
            equity_point["position_value"],
            expected_position_value,
            places=10,
        )

        self.assertAlmostEqual(
            equity_point["equity"],
            equity_point["cash"] + expected_position_value,
            places=10,
        )

    def test_expectancy_metrics(self):
        candles = [
            make_candle(0, 100, 101, 99, 100),
            make_candle(1, 100, 150, 99, 145),
        ]

        result = self.run_simulation(candles)

        trade = result["trades"][0]
        metrics = result["metrics"]

        expected_expectancy = trade["net_pnl"]

        expected_expectancy_r = (
            trade["net_pnl"] / trade["risk_amount"]
        )

        self.assertAlmostEqual(
            metrics["expectancy"],
            expected_expectancy,
            places=10,
        )

        self.assertAlmostEqual(
            metrics["expectancy_r"],
            expected_expectancy_r,
            places=10,
        )

        self.assertAlmostEqual(
            metrics["average_r"],
            expected_expectancy_r,
            places=10,
        )

    def test_profit_factor_without_losses(self):
        candles = [
            make_candle(0, 100, 101, 99, 100),
            make_candle(1, 100, 150, 99, 145),
        ]

        result = self.run_simulation(candles)

        metrics = result["metrics"]

        self.assertEqual(metrics["number_of_trades"], 1)
        self.assertEqual(metrics["losing_trades"], 0)

        self.assertIsNone(
            metrics["profit_factor"]
        )

        # The result must remain JSON-compatible.
        self.assertFalse(
            isinstance(metrics["profit_factor"], float)
            and math.isinf(metrics["profit_factor"])
        )

    def test_invalid_ohlc_data_is_rejected(self):
        candles = [
            make_candle(0, 100, 101, 99, 100),
            make_candle(1, 100, 95, 90, 96),
        ]

        signal = make_signal(
            candles[1]["open_time"]
        )

        with self.assertRaises(ValueError):
            simulate_trades(
                signals=[signal],
                four_hour_candles=candles,
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
