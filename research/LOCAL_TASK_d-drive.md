# Task for the local session (has D: access, repo `trading_research`)

Do not invent results: anything not run must be reported as `NOT RUN`. Invariants apply to everything below:
DuckDB `read_only=True` only; Train `2022-04-18..2024-12-31` only; OOS 2025 closed, Holdout 2026 untouched; no edits to closed sets (H1-C7, W1, D1, `results/oos2025`); DSR/PBO/Haircut/MinTRL diagnostic only; Rule 8 (`MANUAL ENTRY ONLY — NOT TRANSMITTED`); dashboard GET/HEAD-only (405 on writes, Basic Auth + security headers); `events.jsonl` untouched (hash before/after); no stray `ownership.json`, `*.lock`, `.last_red*`.

## A. Repo / dashboard check (`main`, expect `b661bd3`)
1. `git rev-parse HEAD`, `git status -sb`; confirm it is `b661bd3` and clean.
2. Read-only review of dashboard routes/UI: RTL/DARK tab consolidation; REALTIME/DELAYED/STALE badges vs the 10-min rule; Rule 8 labels; confirm write methods return 405 and unauthenticated requests return 401 (test client or localhost only).
3. Hash `events.jsonl` before and after everything (sha256) and report equality.

## B. Read-only Train coverage audit (counts and date ranges only; no row dumps, no P&L)
Connect with `duckdb.connect(path, read_only=True)`; every query has `date BETWEEN '2022-04-18' AND '2024-12-31'`; assert max date read <= 2024-12-31.
For each of: VIX, VIX3M, VIX9D, VIX6M, VX futures (by expiry rank), SPXW term-structure proxy (ATM IV by expiry), VIX options report:
- first/last date, sessions with data vs Train trading sessions, largest gap, bar granularity;
- `ts_available` vs `ts_event` semantics present or not;
- VIX options: sessions with chains, median strikes per expiry, share with `bid>0`, median (ask-bid)/mid, OI/volume present;
- VX: expiries per session (M1..M4).
Decision gate: if VX or VIX-option quotes are sparse/missing, say so and stop (no substitution).

## C. Checks
`ruff check src tests .claude/hooks dashboard scripts`, `pytest dashboard -q`, `pytest -q`; run `--rebaseline` only if a protected file changed (it should not). List stray `ownership.json`, `*.lock`, `.last_red*` (expect none).

## D. Report back (append to `research/SHARED_STATUS.md` in `davidel25/-`, push to a branch there)
Add one dated entry, max ~15 lines:
- A: HEAD sha; UI/route findings as pass/fail bullets; 405/401 results; events.jsonl hash equal yes/no.
- B: one compact table (instrument | first | last | sessions | gaps | notes) for Train; gate decision.
- C: lint/test results (counts); rebaseline yes/no; stray files none/listed.
- Anything NOT RUN, with the reason.
Also paste the table into section 1 of `research/2026-12-10_VIX-TERM-STRUCTURE-plan.md` (replace PENDING). Plan stays un-frozen.
