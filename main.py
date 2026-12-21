"""Harbor Lantern Rotation — Solana 1H bar paper sprint entry.

Deterministic cross-sectional rotation over the seven hourly-bar symbols.

Idea: in a 72-hour forward window the buy-and-hold baseline is beaten either
by riding the strongest names when the tape is broadly rising, or by holding
mostly cash and only the least-damaged names when it is not. Every six bars
the bot ranks all symbols by an 18-hour log return penalised by realised
volatility over the same span, reads market breadth (share of symbols up
over 18h), and sets total exposure from that breadth: near-full when most
names rise, roughly a third when most fall. The top three positive scores
share the exposure, capped under the 25% per-name limit.

Between rotations a position is cut if it falls 9% from its highest close
since entry, and underweight targets are topped up from idle cash (sale
proceeds only fund buys from the next bar, per the harness rules). No
clock, network or randomness is read, so two runs agree byte for byte.
"""

import math
import os
import statistics
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

LOOKBACK = 18          # hours of history for score and breadth
REBALANCE_EVERY = 6    # bars between rotations
TOP_K = 3              # names held at once
VOL_PENALTY = 0.5      # weight of realised vol in the score
MAX_NAME_WEIGHT = 0.24 # stay under the 25% cap
STRONG_EXPOSURE = 0.96 # breadth >= 1/2 of names rising
WEAK_EXPOSURE = 0.36   # breadth below that: mostly cash
TRAIL_STOP = 0.09      # exit 9% below the best close since entry
MIN_TRADE_FRACTION = 0.02  # ignore target changes under 2% of equity
SLIPPAGE_BPS = 300

history = {}   # symbol -> list of closes (ints, harness price scale)
targets = {}   # symbol -> target weight (fraction of equity)
peak_close = {}  # symbol -> highest close seen while held


def score(symbol):
    closes = history[symbol]
    span = min(LOOKBACK, len(closes) - 1)
    if span < 4:
        return None
    drift = math.log(closes[-1] / closes[-1 - span])
    hourly = [math.log(closes[i] / closes[i - 1]) for i in range(len(closes) - span, len(closes))]
    vol = statistics.pstdev(hourly) * math.sqrt(span)
    return drift - VOL_PENALTY * vol


def rotate(state):
    """Recompute target weights from the latest closes."""
    global targets
    scored = {}
    rising = 0
    counted = 0
    for symbol in state.symbols:
        closes = history.get(symbol, [])
        span = min(LOOKBACK, len(closes) - 1)
        if span < 4:
            continue
        counted += 1
        if closes[-1] > closes[-1 - span]:
            rising += 1
        value = score(symbol)
        if value is not None:
            scored[symbol] = value
    if not scored or counted == 0:
        return
    breadth = rising / counted
    exposure = STRONG_EXPOSURE if breadth >= 0.5 else WEAK_EXPOSURE
    ranked = sorted(scored, key=lambda s: (-scored[s], s))
    picks = [s for s in ranked[:TOP_K] if scored[s] > 0]
    new_targets = {}
    if picks:
        each = min(MAX_NAME_WEIGHT, exposure / len(picks))
        for symbol in picks:
            new_targets[symbol] = each
    targets = new_targets


def on_batch(state, batch):
    for bar in batch["bars"]:
        history.setdefault(bar["symbol"], []).append(int(bar["c"]))
    if state.warming_up:
        return []
    seq = state.seq - state.warmup_bars
    if seq % REBALANCE_EVERY == 0:
        rotate(state)

    equity = state.equity
    if equity <= 0:
        return []
    orders = []
    cash = state.cash

    # Trailing-stop exits and reductions first; their proceeds land next bar.
    for symbol in sorted(state.positions):
        holding = state.positions[symbol]
        closes = history.get(symbol, [])
        if closes:
            peak_close[symbol] = max(peak_close.get(symbol, closes[-1]), closes[-1])
        held_value = state.value(symbol, holding.qty)
        target_value = targets.get(symbol, 0.0) * equity
        stopped = (
            closes
            and peak_close.get(symbol, 0) > 0
            and closes[-1] <= peak_close[symbol] * (1 - TRAIL_STOP)
        )
        if stopped:
            orders.append({
                "side": "sell", "symbol": symbol, "qty": holding.qty,
                "max_slippage_bps": SLIPPAGE_BPS,
            })
            targets.pop(symbol, None)
            peak_close.pop(symbol, None)
        elif held_value - target_value > MIN_TRADE_FRACTION * equity:
            excess = held_value - target_value
            qty = int(holding.qty * excess // max(held_value, 1))
            if qty > 0:
                orders.append({
                    "side": "sell", "symbol": symbol, "qty": qty,
                    "max_slippage_bps": SLIPPAGE_BPS,
                })

    # Buys: bring each target up to weight with cash already on hand.
    for symbol in sorted(targets):
        target_value = targets[symbol] * equity
        holding = state.positions.get(symbol)
        held_value = state.value(symbol, holding.qty) if holding else 0
        gap = int(target_value - held_value)
        if gap <= MIN_TRADE_FRACTION * equity:
            continue
        spend = min(gap, cash, state.weight_room(symbol))
        if spend < 1_000_000:  # harness minimum notional, quote units
            continue
        orders.append({
            "side": "buy", "symbol": symbol,
            "notional_quote_units": spend,
            "max_slippage_bps": SLIPPAGE_BPS,
        })
        cash -= spend
        closes = history.get(symbol, [])
        if closes and symbol not in peak_close:
            peak_close[symbol] = closes[-1]
    return orders[:16]


if __name__ == "__main__":
    makefun_bars.run(on_batch)
