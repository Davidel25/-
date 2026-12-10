# Research plan (DRAFT, not frozen): VIX term-structure / contango, defined-risk options

Date: 2026-12-10 | Status: **DRAFT, un-frozen. No backtest run. No data read.** Becomes a pre-registration only after the coverage audit below passes and a trial count N is declared.

## 0. Invariants (inherited, non-negotiable)
- DB: `D:/trading_research/db/market_data.duckdb`, `duckdb.connect(..., read_only=True)` only.
- Train = `2022-04-18 .. 2024-12-31` is the only window ever queried. OOS 2025 stays closed/frozen; Holdout 2026 stays locked. Every query carries a hard date predicate plus an assertion on max date read.
- Closed/frozen sets (H1-C7, W1, D1, `results/oos2025`), `events.jsonl`: untouched.
- DSR / PBO / Haircut / MinTRL are **diagnostic only**: no pass/fail gating, no rule change from them.
- Rule 8: research code only. `MANUAL ENTRY ONLY — NOT TRANSMITTED`; no order wiring, no alert wiring, dashboard stays GET/HEAD-only.

## 1. Data availability (what is verified vs. open)
Live-availability baseline (user-supplied from an earlier check; **not** re-verified in this session, and it says nothing about Train history):
| Source | Instrument | Baseline |
|---|---|---|
| IBKR | VIX | last ~22.05, frozen/stale ~8 min |
| IBKR | VIX3M | ~22.08 prior close (frozen) |
| IBKR | VIX9D / VIX6M | prior close (frozen) |
| IBKR | VX ladder | delayed ~10-14 min (no realtime CFE/index permission) |
| IBKR | VIX options | bid/ask + midpoint IV ~145-149%; history depth beyond a small bar check unverified |
| Unusual Whales | VIX spot/close | blocked/null |
| Unusual Whales | VIX3M / VX | absent |
| Unusual Whales | VIX options | prior-session IV term structure and day-state (`iv_rank` ~35.7), prior chain/tape: context only |
Implications: a live/forward term-structure signal cannot be point-in-time real-time with this stack (VX delayed, VIX3M/9D/6M frozen), so any forward use is limited to prior-close decisions. The IV level of ~145-149% on VIX options is a vol-of-vol quote, not comparable to SPX IV. UW is context only and never a research data source.

Train coverage in the local DuckDB (counts and date ranges only):
| Instrument | First | Last | Sessions | Notes |
|---|---|---|---|---|
| VIX / VIX3M / VIX9D / VIX6M | n/a | n/a | 0 | absent: no VIX-like symbol in `download_log` or `underlying_1m` (Train) |
| VX futures (M1..M4) | n/a | n/a | 0 | absent: no VX/VIX symbol or root in `option_quotes_1m` or `underlying_1m` (Train) |
| SPXW term-structure proxy | 2022-04-18 | 2024-12-31 | 680 of 681 SPX sessions | at the 09:33 bar, 17 / 25 (median) / 31 distinct SPXW expiries within 45d (min / median / max per session); own-chain IV only, not a VIX substitute |
| VIX options | n/a | n/a | 0 | absent: 0 rows with VIX/VX symbol or root in Train, so no bid/ask, OI or volume stats exist |
Audit run 2026-12-10 on `D:/trading_research/db/market_data.duckdb`, `read_only=True`, predicate `trade_date BETWEEN '2022-04-18' AND '2024-12-31'`, counts and ranges only. SPX Train: 681 sessions, 09:30-16:00, 1-min bars, `download_log` all `done`.
**Decision gate: VX and VIX-option quotes are missing on Train, so the study is NOT RUN. No substitution.**

Coverage audit to run first (read-only, Train predicate), output = one coverage table, no P&L:
1. Per instrument: first/last date, sessions with data, gaps, bar granularity, `ts_available` vs `ts_event` semantics.
2. VIX options: sessions with chains, strikes per expiry, share of rows with `bid>0`, bid/ask width distribution, OI/volume.
3. VX: which expiries exist per session (M1..M4), settlement-day handling.
4. Decision gate: if VX **or** VIX-option quotes are missing/sparse on Train, the study is **not run**; report the gap only. No substitution by synthetic prices.

## 2. Signal definitions (candidates; all fixed before reading data)
- Term-structure state, using only values with `ts_available < t`:
  - `slope_1 = VIX3M / VIX - 1` (contango if > 0), `slope_2 = VIX / VIX9D - 1`, VX roll `M2/M1 - 1` (needs VX).
  - States: contango (`slope_1 >= +c`), flat, backwardation (`slope_1 <= 0`), with a single fixed `c` and no sweep.
- Decision time t: one fixed time per session (e.g. 10:00 ET) or prior close; never intraday-optimised.
- Percentile features use strictly prior sessions (>= 60 sessions of history else skip).

## 3. Candidate structures (defined-risk only; no naked short vol, no short VX)
| ID | Regime | Structure | Max loss |
|---|---|---|---|
| T1 | Deep contango, calm | VIX bear call spread (short near-ATM call, long higher call), 20-45 DTE | width - credit |
| T2 | Backwardation | VIX bull call debit spread | debit |
| T3 | Contango roll, optional | VIX put debit spread vs. futures-implied forward | debit |
Notes: VIX options price off the **VX future of the same expiry**, not spot VIX, so strikes/moneyness are measured vs. the matching VX forward (requires VX; otherwise T1-T3 are not evaluable). Fixed width grid, single fixed DTE band, one-lot sizing, max 1 open per structure.

## 4. Point-in-time rules
- Only rows with `ts_available < t`; no revised/settled values in a signal. VIX index prints used at the time they were published.
- Expiry/settlement: VIX options settle on the SOQ (special opening quotation) of the Wednesday expiry; positions are closed before the last trading day (fixed exit rule), never held to settlement.
- No corporate-event or holiday-calendar lookahead; trading calendar from the DB only.
- Skipped trades (no qualifying contract) are counted and reported, never replaced.

## 5. Execution / costs
- Fill model: `mid ± k*half-spread`, `k in {0, 0.5, 1.0}`, **k = 0.5 primary**; spreads priced as the net of legs (each leg slipped).
- Fees: $0.65/contract/side placeholder + exchange/regulatory per-contract fees (to be confirmed with the account's actual schedule; not assumed higher precision than known).
- VIX options are wide and thin: require `bid>0` on all legs, `(ask-bid)/mid <= 25%` per leg, OI floor; otherwise skip.
- Exits fixed in advance: profit target (% of max profit/debit), stop (multiple of credit/debit), time exit at fixed DTE; same-bar ambiguity = adverse first.
- P&L per 1 lot (x100), mark-to-bid/ask for exits, no mid marks for realised P&L.

## 6. Splits and statistics
- Train only for development and the single pre-registered backtest. OOS 2025 is opened at most once, under a separate pre-registration, after Train is closed; Holdout 2026 is never touched here.
- Trials counted honestly (cells x k x structure variants), added to the global trial count (currently stated as 101 in the EM-REVERSAL-NAKED note; reconcile before freezing).
- Diagnostics reported, not gated: DSR, PBO (CSCV; weakly informative with few cells), Holm/BHY haircut on primary-k t-stat, MinTRL. Also per-trade table summaries: n, mean net P&L, win rate, avg win/loss, max DD, worst trade, coverage and skip reasons.
- Overlap/autocorrelation: weekly VIX expiries cluster; use non-overlapping entries or block-bootstrap CIs and state which.

## 7. Known risks to state up front
Few independent regimes in Train (2022 bear, 2023 low-vol, Aug-2024 spike, 3 years only); short-vol payoffs are skewed, so mean P&L with n small is misleading; contango is the default state, so "signal" may mostly proxy a constant short-vol bet.

## 8. Next steps (in order)
1. Paste the verified IBKR/UW availability notes into section 1.
2. Run the read-only coverage audit on a machine that has the DuckDB.
3. If the gate passes: finalise parameters, declare N, freeze as a pre-registration, then run once.
