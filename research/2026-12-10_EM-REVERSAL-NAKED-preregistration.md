# Pre-registration: EM-REVERSAL-NAKED (SPXW, Train only)

Date: 2026-12-10 | Status: FROZEN before any data read | Trials: **N = 99 + 2 = 101** (99 prior, 2 new cells)

## Scope / invariants
- Data: `D:/trading_research/db/market_data.duckdb`, `duckdb.connect(..., read_only=True)`.
- Window: **Train only, 2022-04-18 .. 2024-12-31**. Zero reads of OOS 2025 / Holdout 2026 (hard date predicate on every query + assertion on max date read).
- Untouched: closed sets H1-C7, W1, D1; PSE-v1, PSE-v2, STRUCTURAL-REGIME, D1F, `events.jsonl`, d1f-scan, `engine/`, scheduled tasks.
- Rule 8: research code only; no order transmission, no live alert wiring; dashboard stays GET-only.
- No post-hoc tuning: every parameter below is final. Any change = new pre-registration and N+1.

## Mechanics
1. **EM (per session):** `EM = S0 * IV_atm * sqrt(1/252)`, `S0` = last SPX print and `IV_atm` = ATM IV of the nearest expiry with >=1 DTE, both from rows with `ts_available < t` (t = 09:35 ET; nothing later). `Upper = S0+EM`, `Lower = S0-EM`. Fixed for the day.
2. **Bull reversal (Long Call):** 1-min price low <= `Lower + 0.10*EM`; then >=3 consecutive bars with no new session low; then 2 consecutive bar closes `> Lower`. Signal at the close of the 2nd reclaim bar; enter next bar (no look-ahead).
3. **Bear reversal (Long Put):** mirror: high >= `Upper - 0.10*EM`; >=3 bars no new high; 2 consecutive closes `< Upper`.
4. Entry window 10:00-15:00 ET; at most one trade per side per day (first valid signal); no re-entry after exit.
5. **Contract:** single naked option, right = call (bull) / put (bear); `|Delta|` in [0.55, 0.65] (broker/model delta, ts_available < entry); DTE 7-14, pick closest to 10 (tie: lower DTE, then delta closest to 0.60); `bid > 0`; `(ask-bid)/mid <= 25%`. No qualifying contract = no trade (counted as skipped).
6. **Exits (checked on bid, 1-min bars after entry):** target +40% of entry cost; stop -35%; mandatory time exit at 2 DTE (close of the day when DTE reaches 2; never hold to expiry). Same-bar target+stop: stop assumed first.
7. **Cells:** A = both sides unconditional; B = A plus `IV Rank < 60%` (ATM IV percentile over the prior 252 sessions, strictly prior data; skipped if <60 sessions of history).

## Costs
Entry at ask, exit at bid (full spread) is the `k=1.0` bound. Cost model: entry price = mid + k*half-spread, exit = mid - k*half-spread, plus a fixed commission of $0.65/contract/side. `k in {0, 0.5, 1.0}`; **k = 0.5 primary**. P&L per 1 lot (x100).

## Reported (per cell, per side, per k)
n, mean net P&L, win rate, avg win vs avg loss, max drawdown, worst trade, mean MAE, mean MFE; plus skipped-signal counts and coverage (sessions, signals, trades, skip reasons).

## Diagnostics only (N = 101; no pass/fail gating from them)
DSR, PBO (CSCV over the 2 cells' daily series, stated as weakly informative), Holm and BHY haircut on the primary-k mean P&L t-stat, MinTRL. Results do not modify any rule here.

## Output
`results/em_reversal_train/` (trades CSV, summary tables, coverage log, script hash). Untested assumptions are reported, not patched.
