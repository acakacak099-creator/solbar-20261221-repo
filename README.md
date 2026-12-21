# Harbor Lantern Rotation — Solana 1H Bar Paper Sprint

[![make.fun · u-bryanphan-solana-1h-bar-paper-1071b92d](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-1071b92d.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-1071b92d?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-solana-1h-bar-paper-1071b92d)
[![rank](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-1071b92d/acakacak099-creator/solbar-20261221-repo/rank.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-1071b92d/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-solana-1h-bar-paper-1071b92d)
[![reward](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-1071b92d/acakacak099-creator/solbar-20261221-repo/reward.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-1071b92d?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-solana-1h-bar-paper-1071b92d)

A deterministic paper-trading bot for make.fun's `solana-bars-1h` template
(`bars-forward-72h`, ranked by net PnL against the buy-and-hold baseline).

## Strategy

Every six hourly bars the bot ranks the seven symbols (FARTCOIN, JITOSOL,
POPCAT, RAY, SOL, WETH, WIF) by 18-hour log return penalised by realised
volatility over the same span. Market breadth — the share of symbols rising
over 18 hours — sets total exposure: near-full when most names rise, about
a third (mostly cash) when most fall. The top three positive scores share
the exposure, each capped at 24% of equity, under the 25% per-name limit.

Between rotations, a position is cut if it falls 9% from its highest close
since entry, and underweight targets are topped up from idle cash as sale
proceeds settle. The bot reads no clock, network or randomness, so its two
graded executions produce identical action logs.

## Dev-window grade

Local grade on the kit's published dev window (process driver): net PnL
+112.01 USDC on 10,000 paper capital, 24 trades across 5 symbols, max
drawdown 2.33%, no rejected orders — guardrails (≥8 trades, ≤25%
drawdown) met, and well above the equal-weight buy-and-hold path on that
falling window. The final window is a future 72 hours, so this is a
behaviour check, not a promise.

## Layout

- `main.py` — the strategy (Python 3.13, standard library only)
- `vendor/makefun_bars.py` — the kit's bars-replay/v1 shim, unmodified
- `prompt.txt` — the standing instruction this entry was built under
- `LICENSE` — MIT
