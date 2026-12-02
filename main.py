"""Slow trend-breakout bot for the cbBTC 24h race (agent-fun/bars-replay/v1).

The harness sends a hello, then one batch per minute carrying the bar that
just closed. This bot answers each batch with orders only when a slow trend
filter and a fresh breakout agree, builds the position in small tranches,
and leaves on a wide take-profit, a tighter stop, or a maximum hold.
Everything is a pure function of the bars seen so far, so two runs over the
same window produce the same orders byte for byte.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

FAST_SPAN = 40
SLOW_SPAN = 120
BREAKOUT_BARS = 60
VOL_WINDOW = 20
VOL_MIN_BPS = 4
TRANCHE_UNITS = 100_000_000
MAX_COST_UNITS = 900_000_000
TAKE_PROFIT_BPS = 200
STOP_LOSS_BPS = 100
MAX_HOLD_BARS = 240
MAX_SLIPPAGE_BPS = 250
MIN_NOTIONAL_UNITS = 1_000_000


def ema_step(previous, value, span):
    weight = 2.0 / (span + 1)
    return previous + weight * (value - previous)


def breakout_level(closes):
    window = closes[-BREAKOUT_BARS - 1:-1]
    if len(window) < BREAKOUT_BARS:
        return None
    return max(window)


def volatility_bps(closes):
    if len(closes) <= VOL_WINDOW:
        return 0
    total = 0
    recent = closes[-VOL_WINDOW - 1:]
    for earlier, later in zip(recent, recent[1:]):
        if earlier > 0:
            total += abs(later - earlier) * 10_000 // earlier
    return total // VOL_WINDOW


class SlowBreakoutBot:
    def __init__(self):
        self.closes = []
        self.ema_fast = None
        self.ema_slow = None
        self.entry_seq = None
        self.previous_qty = 0

    def fresh_close(self, batch):
        for bar in batch["bars"]:
            if bar["symbol"] == SYMBOL:
                return int(bar["c"])
        return None

    def record_close(self, close):
        self.closes.append(close)
        if self.ema_fast is None:
            self.ema_fast = float(close)
            self.ema_slow = float(close)
        else:
            self.ema_fast = ema_step(self.ema_fast, close, FAST_SPAN)
            self.ema_slow = ema_step(self.ema_slow, close, SLOW_SPAN)

    def trend_is_up(self):
        return self.ema_fast is not None and self.ema_fast > self.ema_slow

    def entry_signal(self, close):
        if len(self.closes) <= SLOW_SPAN:
            return False
        if not self.trend_is_up():
            return False
        level = breakout_level(self.closes)
        if level is None or close <= level:
            return False
        return volatility_bps(self.closes) >= VOL_MIN_BPS

    def buy_order(self, state):
        room = state.weight_room(SYMBOL)
        amount = min(TRANCHE_UNITS, state.cash, room)
        if amount < MIN_NOTIONAL_UNITS:
            return []
        return [{
            "side": "buy",
            "symbol": SYMBOL,
            "notional_quote_units": amount,
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }]

    def sell_order(self, qty):
        return [{
            "side": "sell",
            "symbol": SYMBOL,
            "qty": qty,
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }]

    def exit_due(self, state, holding):
        value = state.value(SYMBOL, holding.qty)
        if value * 10_000 >= holding.cost * (10_000 + TAKE_PROFIT_BPS):
            return True
        if value * 10_000 <= holding.cost * (10_000 - STOP_LOSS_BPS):
            return True
        if self.entry_seq is not None and state.seq - self.entry_seq >= MAX_HOLD_BARS:
            return True
        return False

    def on_batch(self, state, batch):
        close = self.fresh_close(batch)
        if close is None:
            return []
        self.record_close(close)

        holding = state.positions.get(SYMBOL)
        qty = holding.qty if holding is not None else 0
        if qty > 0 and self.previous_qty == 0:
            self.entry_seq = state.seq
        if qty == 0:
            self.entry_seq = None
        self.previous_qty = qty

        if state.warming_up:
            return []

        if qty > 0:
            if self.exit_due(state, holding):
                return self.sell_order(qty)
            if holding.cost < MAX_COST_UNITS and self.trend_is_up() and close > self.ema_fast:
                return self.buy_order(state)
            return []

        if self.entry_signal(close):
            return self.buy_order(state)
        return []


bot = SlowBreakoutBot()
makefun_bars.run(bot.on_batch)
