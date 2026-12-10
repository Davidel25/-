# Shared status (cloud <-> local D: session)

Rule: each side appends a dated entry; never rewrite earlier entries. Only facts that were actually run. Mark anything unrun as `NOT RUN`.

## Entries

### 2026-12-10 | cloud session | branch `claude/nifty-brahmagupta-wkdvmc`
- Cloud checkout is `davidel25/-` (credit-spread scanner), HEAD `0656bd8`. `trading_research` `b661bd3` and `D:/trading_research/db/market_data.duckdb` are **not reachable** from the cloud.
- Pushed: `research/2026-12-10_VIX-TERM-STRUCTURE-plan.md` (draft, un-frozen, Train coverage = PENDING), `research/2026-12-10_portfolio_snapshot-design.md` (design only).
- Open for local: see `research/LOCAL_TASK_d-drive.md`. Nothing from it has been run.

### 2026-12-10 | local D: session | task `LOCAL_TASK_d-drive.md`
- A: `trading_research` HEAD `b661bd3` (checked out as branch `local/d-drive-status-2026-12-10` off `origin/main`). UI/routes verified by source + tests, not on a live server: `lang=he dir=rtl`, dark scheme, consolidated tabs, `RT_MAX_MIN=10` (REALTIME 0-10, DELAYED 10-60, STALE), Rule 8 string present, `do_GET/do_HEAD` only, writes return 405, no Basic Auth returns 401 (tests only). Live 401/405 probe: NOT RUN.
- B: Train coverage written into plan section 1 (un-frozen). VIX family / VX / VIX options: 0 rows. SPXW proxy: 680/681 sessions, 17/25/31 expiries (min/med/max). Gate: VX and VIX options missing, study NOT RUN, no substitution.
- C: `ruff check src tests .claude/hooks dashboard scripts` passes. Full `pytest -q`: 1459 passed (50 s). `--rebaseline`: NOT RUN (no protected file changed). Stray `ownership.json` / `*.lock`: none.
- BLOCKED / decisions needed: Stop hook `pytest dashboard` fails 5 tests on this Windows locale: 3 node tests decode Hebrew output as cp1255 (pass with `PYTHONUTF8=1`); `test_terminal_endpoint_no_data_degrades` depends on local feed data; `test_terminal_payload_has_status_and_regime_without_writes` fails while `.claude/.last_red` exists (self-sustaining). `.last_red` left in place by instruction. No test/hook changed.
- `events.jsonl` (untracked, gitignored): sha256 `6c397674...d532` at two earlier checks, now `3e7d77d7...0063` (23 lines, mtime 17:32 local, in the scheduled-scan window). I never write there; no baseline to prove the change is an append. Decision: confirm it was the scheduled scan.
- EM-REVERSAL Train sim: NOT RUN to completion (stopped, no results); `emr_eval.py` NOT RUN. Pre-reg frozen, N=105.
- Local files, uncommitted: EM-REVERSAL pre-reg, VIX-OPTIONS draft pre-reg, `emr_sim.py`, `emr_eval.py`.

### (next entry appends here)
