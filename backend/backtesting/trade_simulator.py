import math
import pandas as pd


def _to_timestamp(value):
    """Convert a timestamp to an integer in milliseconds."""
    if value is None:
        return None

    try:
        number = float(value)
        if not math.isfinite(number):
            return None
        return int(number)
    except (TypeError, ValueError, OverflowError):
        return None


def _prepare_candles(candles):
    """Validate, normalize and sort 4H candles."""
    if candles is None or len(candles) == 0:
        raise ValueError("Candle data is empty.")

    df = pd.DataFrame(candles).copy()

    required = [
        "open_time",
        "close_time",
        "open",
        "high",
        "low",
        "close",
    ]

    for column in required:
        if column not in df.columns:
            raise ValueError(f"Missing candle column: {column}")

        df[column] = pd.to_numeric(
            df[column],
            errors="coerce",
        )

    if df[required].isnull().any().any():
        raise ValueError("Candle data contains invalid values.")

    if not df[required].map(
        lambda value: math.isfinite(float(value))
    ).all().all():
        raise ValueError("Candle data contains non-finite values.")

    df = df.sort_values("open_time").reset_index(drop=True)

    if df["open_time"].duplicated().any():
        raise ValueError("Duplicate candle timestamps found.")

    if (df["open_time"] < 0).any():
        raise ValueError("Invalid candle open timestamps.")

    if (df["close_time"] <= df["open_time"]).any():
        raise ValueError("Invalid candle time range.")

    price_columns = ["open", "high", "low", "close"]

    if (df[price_columns] <= 0).any().any():
        raise ValueError("Candle prices must be positive.")

    if (df["high"] < df["low"]).any():
        raise ValueError("Invalid candle high/low values.")

    if (
        df["high"] < df[["open", "close"]].max(axis=1)
    ).any():
        raise ValueError("Candle high is inconsistent with OHLC.")

    if (
        df["low"] > df[["open", "close"]].min(axis=1)
    ).any():
        raise ValueError("Candle low is inconsistent with OHLC.")

    return df


def _calculate_metrics(
    initial_capital,
    final_equity,
    trades,
    equity_curve,
):
    """Calculate backtesting performance metrics."""

    total_return = (
        (final_equity / initial_capital) - 1
        if initial_capital > 0
        else 0.0
    )

    pnls = [
        float(trade["net_pnl"])
        for trade in trades
    ]

    winning_trades = [
        pnl for pnl in pnls if pnl > 0
    ]

    losing_trades = [
        pnl for pnl in pnls if pnl < 0
    ]

    win_rate = (
        len(winning_trades) / len(trades)
        if trades
        else 0.0
    )

    gross_profit = sum(winning_trades)
    gross_loss = abs(sum(losing_trades))

    if gross_loss > 0:
        profit_factor = gross_profit / gross_loss
    elif gross_profit > 0:
        profit_factor = None
    else:
        profit_factor = 0.0

    average_trade = (
        sum(pnls) / len(pnls)
        if trades
        else 0.0
    )

    valid_r_values = [
        trade["net_pnl"] / trade["risk_amount"]
        for trade in trades
        if trade["risk_amount"] > 0
    ]

    average_r = (
        sum(valid_r_values) / len(valid_r_values)
        if valid_r_values
        else 0.0
    )

    # Expectancy in account currency per trade.
    expectancy = average_trade

    # Expectancy normalized by initial trade risk.
    expectancy_r = average_r

    peak_equity = initial_capital
    max_drawdown = 0.0

    for point in equity_curve:
        equity = point["equity"]

        peak_equity = max(peak_equity, equity)

        if peak_equity > 0:
            drawdown = (
                peak_equity - equity
            ) / peak_equity

            max_drawdown = max(
                max_drawdown,
                drawdown,
            )

    return {
        "initial_capital": initial_capital,
        "final_equity": final_equity,
        "total_return": total_return,
        "win_rate": win_rate,
        "profit_factor": profit_factor,
        "maximum_drawdown": max_drawdown,
        "average_r": average_r,
        "expectancy": expectancy,
        "expectancy_r": expectancy_r,
        "number_of_trades": len(trades),
        "winning_trades": len(winning_trades),
        "losing_trades": len(losing_trades),
        "average_trade_pnl": average_trade,
    }


def simulate_trades(
    signals,
    four_hour_candles,
    initial_capital=50.0,
    risk_per_trade=0.01,
    fee_rate=0.001,
    slippage_rate=0.0005,
):
    """
    Simulate Spot Long trades using historical signals
    and 4H candles.

    Entry:
        Next candle open after a BUY signal.

    Risk:
        1% of available capital by default.

    Targets:
        TP1 = Entry + 2R
        TP2 = Entry + 3R

    Position management:
        Close 50% at TP1.
        Move remaining stop to cost-adjusted breakeven.

    Exit signals:
        Daily trend becomes BEARISH.
        MACD < MACD_SIGNAL and RSI < 45.

    Conservative intrabar assumption:
        Stop loss is checked before profit targets.
    """

    numeric_settings = {
        "initial_capital": initial_capital,
        "risk_per_trade": risk_per_trade,
        "fee_rate": fee_rate,
        "slippage_rate": slippage_rate,
    }

    for name, value in numeric_settings.items():
        try:
            numeric_value = float(value)
        except (TypeError, ValueError):
            raise ValueError(f"Invalid {name}.")

        if not math.isfinite(numeric_value):
            raise ValueError(f"Invalid {name}.")

    initial_capital = float(initial_capital)
    risk_per_trade = float(risk_per_trade)
    fee_rate = float(fee_rate)
    slippage_rate = float(slippage_rate)

    if initial_capital <= 0:
        raise ValueError("Initial capital must be positive.")

    if not 0 < risk_per_trade <= 1:
        raise ValueError(
            "Risk per trade must be between 0 and 1."
        )

    if not 0 <= fee_rate < 1:
        raise ValueError("Invalid fee rate.")

    if not 0 <= slippage_rate < 1:
        raise ValueError("Invalid slippage rate.")

    if not signals:
        raise ValueError("Signal data is empty.")

    df = _prepare_candles(four_hour_candles)

    cash = initial_capital
    position = None
    trades = []
    equity_curve = []

    pending_exit_reason = None

    # Diagnostic counters: these do not affect trade execution.
    diagnostics = {
        "buy_signals": 0,
        "scheduled_buy_signals": 0,
        "invalid_entry_time": 0,
        "entry_time_not_found": 0,
        "skipped_position_open": 0,
        "skipped_duplicate_entry_time": 0,
        "invalid_atr": 0,
        "invalid_entry_price": 0,
        "invalid_stop_loss": 0,
        "invalid_risk_per_unit": 0,
        "invalid_quantity": 0,
        "insufficient_cash": 0,
        "opened": 0,
    }

    # Match each signal to its corresponding 4H candle.
    signals_by_time = {}

    for signal in signals:
        signal_time = _to_timestamp(
            signal.get("signal_time")
        )

        if signal_time is not None:
            signals_by_time[signal_time] = signal

    # Schedule BUY signals for their specified entry candle.
    entries_by_time = {}

    for signal in signals:
        if signal.get("action") != "BUY":
            continue

        diagnostics["buy_signals"] += 1

        entry_time = _to_timestamp(
            signal.get("entry_time")
        )

        if entry_time is not None:
            entries_by_time.setdefault(
                entry_time,
                [],
            ).append(signal)

            diagnostics["scheduled_buy_signals"] += 1

        else:
            diagnostics["invalid_entry_time"] += 1

    def finish_trade():
        """Finalize the current trade and add it to history."""
        nonlocal position

        if position is None:
            return

        position["exit_time"] = position.get(
            "last_exit_time"
        )

        position["status"] = "CLOSED"

        trades.append({
            "symbol": position["symbol"],
            "entry_time": position["entry_time"],
            "exit_time": position["exit_time"],
            "entry_price": position["entry_price"],
            "exit_price": (
                position["events"][-1]["price"]
                if position["events"] else None
            ),
            "stop_loss": position["initial_stop"],
            "take_profit_1": position["take_profit_1"],
            "take_profit_2": position["take_profit_2"],
            "quantity": position["initial_quantity"],
            "remaining_quantity": position["remaining_quantity"],
            "tp1_hit": position["tp1_hit"],
            "net_pnl": position["net_pnl"],
            "risk_amount": position["risk_amount"],
            "fees": position["total_fees"],
            "events": position["events"],
            "exit_reason": (
                position["events"][-1]["type"]
                if position["events"] else None
            ),
            "duration_ms": (
                position["exit_time"] - position["entry_time"]
                if position.get("exit_time") is not None
                else None
            ),
            "status": position["status"],
        })

        position = None

    def execute_sell(
        quantity,
        raw_price,
        timestamp,
        reason,
    ):
        """Execute a sell and update cash, fees and realized PnL."""
        nonlocal cash, position

        if position is None or quantity <= 0:
            return

        quantity = min(
            quantity,
            position["remaining_quantity"],
        )

        if quantity <= 0:
            return

        raw_price = float(raw_price)

        if not math.isfinite(raw_price) or raw_price <= 0:
            raise ValueError("Invalid sell execution price.")

        fill_price = raw_price * (1 - slippage_rate)

        gross_proceeds = quantity * fill_price
        exit_fee = gross_proceeds * fee_rate

        allocated_entry_fee = (
            position["entry_fee"]
            * quantity
            / position["initial_quantity"]
        )

        allocated_entry_cost = (
            quantity * position["entry_price"]
            + allocated_entry_fee
        )

        net_proceeds = gross_proceeds - exit_fee

        realized_pnl = (
            net_proceeds - allocated_entry_cost
        )

        cash += net_proceeds

        position["remaining_quantity"] -= quantity
        position["net_pnl"] += realized_pnl
        position["total_fees"] += exit_fee

        position["last_exit_time"] = timestamp

        position["events"].append({
            "type": reason,
            "time": timestamp,
            "price": fill_price,
            "quantity": quantity,
            "net_pnl": realized_pnl,
            "fee": exit_fee,
        })

        if position["remaining_quantity"] <= (
            position["initial_quantity"] * 1e-10
        ):
            position["remaining_quantity"] = 0.0
            finish_trade()

    def open_trade(signal, candle):
        """Open a new Spot Long position."""
        nonlocal cash, position

        if position is not None:
            diagnostics["skipped_position_open"] += 1
            return

        atr = signal.get("atr_14")

        try:
            atr = float(atr)
        except (TypeError, ValueError):
            diagnostics["invalid_atr"] += 1
            return

        if not math.isfinite(atr) or atr <= 0:
            diagnostics["invalid_atr"] += 1
            return

        open_price = float(candle["open"])

        if not math.isfinite(open_price) or open_price <= 0:
            diagnostics["invalid_entry_price"] += 1
            return

        # Adverse slippage on the buy.
        entry_price = open_price * (1 + slippage_rate)

        stop_loss = entry_price - (1.5 * atr)

        if stop_loss <= 0 or stop_loss >= entry_price:
            diagnostics["invalid_stop_loss"] += 1
            return

        # Estimated loss per unit if stop is executed,
        # including entry and exit fees and exit slippage.
        risk_per_unit = (
            entry_price * (1 + fee_rate)
            - stop_loss
            * (1 - slippage_rate)
            * (1 - fee_rate)
        )

        if risk_per_unit <= 0:
            diagnostics["invalid_risk_per_unit"] += 1
            return

        risk_budget = cash * risk_per_trade

        quantity_by_risk = (
            risk_budget / risk_per_unit
        )

        quantity_by_cash = (
            cash / (entry_price * (1 + fee_rate))
        )

        quantity = min(
            quantity_by_risk,
            quantity_by_cash,
        )

        if not math.isfinite(quantity) or quantity <= 0:
            diagnostics["invalid_quantity"] += 1
            return

        entry_cost = quantity * entry_price
        entry_fee = entry_cost * fee_rate

        total_entry_cost = entry_cost + entry_fee

        if total_entry_cost > cash:
            diagnostics["insufficient_cash"] += 1
            return

        cash -= total_entry_cost

        risk_amount = quantity * risk_per_unit

        r_value = entry_price - stop_loss

        take_profit_1 = entry_price + (2 * r_value)
        take_profit_2 = entry_price + (3 * r_value)

        # Cost-adjusted breakeven trigger.
        breakeven_stop = (
            entry_price
            * (1 + fee_rate)
            / (
                (1 - fee_rate)
                * (1 - slippage_rate)
            )
        )

        position = {
            "symbol": signal.get("symbol"),
            "entry_time": _to_timestamp(
                candle["open_time"]
            ),
            "entry_price": entry_price,
            "initial_quantity": quantity,
            "remaining_quantity": quantity,
            "initial_stop": stop_loss,
            "stop_price": stop_loss,
            "take_profit_1": take_profit_1,
            "take_profit_2": take_profit_2,
            "breakeven_stop": breakeven_stop,
            "risk_amount": risk_amount,
            "entry_fee": entry_fee,
            "total_fees": entry_fee,
            "net_pnl": 0.0,
            "tp1_hit": False,
            "events": [{
                "type": "ENTRY",
                "time": _to_timestamp(
                    candle["open_time"]
                ),
                "price": entry_price,
                "quantity": quantity,
                "fee": entry_fee,
            }],
        }

        diagnostics["opened"] += 1

    # Identify BUY signals whose entry candle is absent
    # from the supplied historical candle data.
    available_open_times = set(
        int(value) for value in df["open_time"]
    )

    for entry_time, scheduled_signals in entries_by_time.items():
        if entry_time not in available_open_times:
            diagnostics["entry_time_not_found"] += len(
                scheduled_signals
            )

    # Main chronological simulation loop.
    for i in range(len(df)):
        candle = df.iloc[i]

        open_time = _to_timestamp(candle["open_time"])
        close_time = _to_timestamp(candle["close_time"])

        candle_open = float(candle["open"])
        candle_high = float(candle["high"])
        candle_low = float(candle["low"])
        candle_close = float(candle["close"])

        # 1. Execute exit signals generated at the previous candle close.
        if position is not None and pending_exit_reason:
            execute_sell(
                position["remaining_quantity"],
                candle_open,
                open_time,
                pending_exit_reason,
            )

        pending_exit_reason = None

        # 2. Open a scheduled BUY position at this candle's open.
        scheduled_signals = entries_by_time.get(
            open_time,
            [],
        )

        if scheduled_signals:
            if position is None:
                open_trade(scheduled_signals[0], candle)

                diagnostics["skipped_duplicate_entry_time"] += (
                    len(scheduled_signals) - 1
                )

            else:
                diagnostics["skipped_position_open"] += (
                    len(scheduled_signals)
                )

        # 3. Check intrabar stop-loss and profit targets.
        if position is not None:

            stop_price = position["stop_price"]

            # Stop-loss has priority over profit targets.
            if candle_low <= stop_price:

                # If price gaps below the stop, use the open price.
                stop_execution_price = (
                    candle_open
                    if candle_open <= stop_price
                    else stop_price
                )

                reason = (
                    "STOP_LOSS"
                    if not position["tp1_hit"]
                    else "BREAKEVEN_STOP"
                )

                execute_sell(
                    position["remaining_quantity"],
                    stop_execution_price,
                    close_time,
                    reason,
                )

            else:
                # TP1: close half of the original position.
                if (
                    not position["tp1_hit"]
                    and candle_high >= position["take_profit_1"]
                ):
                    tp1_price = (
                        candle_open
                        if candle_open >= position["take_profit_1"]
                        else position["take_profit_1"]
                    )

                    half_quantity = (
                        position["initial_quantity"] * 0.5
                    )

                    execute_sell(
                        half_quantity,
                        tp1_price,
                        close_time,
                        "TP1",
                    )

                    if position is not None:
                        position["tp1_hit"] = True

                        # The new breakeven stop becomes active
                        # from the next candle.
                        position["stop_price"] = (
                            position["breakeven_stop"]
                        )

                # TP2: close the remaining position.
                elif (
                    position is not None
                    and candle_high >= position["take_profit_2"]
                ):
                    tp2_price = (
                        candle_open
                        if candle_open >= position["take_profit_2"]
                        else position["take_profit_2"]
                    )

                    execute_sell(
                        position["remaining_quantity"],
                        tp2_price,
                        close_time,
                        "TP2",
                    )

        # 4. Read the signal generated at this candle close.
        current_signal = signals_by_time.get(close_time)

        # Support signal_time values matching candle open_time.
        if current_signal is None:
            current_signal = signals_by_time.get(open_time)

        # 5. Schedule emergency exits for the next candle open.
        if position is not None and current_signal is not None:

            trend = str(
                current_signal.get("trend", "")
            ).upper()

            if trend == "BEARISH":
                pending_exit_reason = "DAILY_TREND_EXIT"

            else:
                try:
                    rsi = float(current_signal["rsi_14"])
                    macd = float(current_signal["macd"])
                    macd_signal = float(
                        current_signal["macd_signal"]
                    )

                    if (
                        math.isfinite(rsi)
                        and math.isfinite(macd)
                        and math.isfinite(macd_signal)
                        and macd < macd_signal
                        and rsi < 45
                    ):
                        pending_exit_reason = "MACD_RSI_EXIT"

                except (KeyError, TypeError, ValueError):
                    pass

        # 6. Record mark-to-market equity at candle close.
        # Estimate net liquidation value after exit costs.
        if position is not None:
            position_value = (
                position["remaining_quantity"]
                * candle_close
                * (1 - slippage_rate)
                * (1 - fee_rate)
            )
        else:
            position_value = 0.0

        equity = cash + position_value

        equity_curve.append({
            "time": close_time,
            "cash": cash,
            "position_value": position_value,
            "equity": equity,
        })

        # 7. Liquidate any remaining position at the last candle close.
    if position is not None:
        last_candle = df.iloc[-1]

        final_exit_reason = (
            pending_exit_reason
            if pending_exit_reason
            else "END_OF_DATA"
        )

        execute_sell(
            position["remaining_quantity"],
            float(last_candle["close"]),
            _to_timestamp(last_candle["close_time"]),
            final_exit_reason,
        )

    final_equity = cash

    # Update the last equity point after final liquidation.
    if equity_curve:
        equity_curve[-1]["cash"] = cash
        equity_curve[-1]["position_value"] = 0.0
        equity_curve[-1]["equity"] = final_equity

    metrics = _calculate_metrics(
        initial_capital,
        final_equity,
        trades,
        equity_curve,
    )

    return {
        "initial_capital": initial_capital,
        "final_equity": final_equity,
        "cash": cash,
        "trades": trades,
        "equity_curve": equity_curve,
        "metrics": metrics,
        "diagnostics": diagnostics,
        "settings": {
            "risk_per_trade": risk_per_trade,
            "fee_rate": fee_rate,
            "slippage_rate": slippage_rate,
            "trading_mode": "SPOT_LONG",
        },
    }
