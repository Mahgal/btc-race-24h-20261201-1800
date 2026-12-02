# btc-race-24h-20261201-1800 — BUILD.md
SEEN: kit RULES/yaml read 2026-12-02; dev gate PnL>0; race guardrail >=1 trade, DD<=25%; opens 2026-12-01T18:00Z, deadline 2026-12-02T18:00Z.
Strategy: EMA40/120 trend + 60-bar breakout + 4bps vol filter, $100 tranches to $900, TP200/SL100 bps, 240-bar max hold, no activity pace.
Grades (process driver): v1 copied prior bot -8.176 (154 trades, fail); v5 slow +12.747; v9 combo +19.459477, 35 trades, DD 0.8116%, action_log sha b09a60921a9a... (grade-local runs bot twice, logs matched).
Revision 2026-12-02: bot rewritten from scratch (EMA40/120 trend, 60-bar breakout, vol filter, tranche scale-in while trend holds, TP200/SL100, 240-bar max hold); dev PnL +20.206078, 30 trades, DD 0.8126%, grade-local double run reproduced byte for byte.
