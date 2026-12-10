# Design note: `data/forward/d1f/portfolio_snapshot.json` (feed for `/api/portfolio`)

Status: design only. No code, no feed, no route added. Rule 8 intact: **MANUAL ENTRY ONLY — NOT TRANSMITTED**; this feed is read-only display of account state and can never carry or trigger an order.

## Purpose
Let the dashboard show real account positions via a read-only `GET /api/portfolio`, with a clear empty state when the file is absent. Same discipline as the existing signed/atomic feeds.

## Producer (outside the dashboard)
- A separate read-only job (IB Gateway `readonly=True`, or the IBKR read connector) writes the file. The dashboard process never writes it and has no write route (`GET`/`HEAD` only; `405` otherwise).
- Atomic write: temp file in the same directory, `fsync`, `os.replace` -> no partial reads. No `*.lock`, `ownership.json` or `.last_red*` files created; single-writer by schedule, not by lock file.
- Signing: detached HMAC-SHA256 (`signature`, `key_id`) over canonical JSON (sorted keys, no whitespace) of everything except `signature`; key lives in `/etc/creditspread/` (root-owned, 0600), never in git or the JSON.
- `data/` is a protected path for git-sync: the feed is untracked runtime data and is never deployed.

## Schema (v1)
| Field | Type | Notes |
|---|---|---|
| `schema_version` | int | 1 |
| `generated_at` | ISO-8601 UTC | producer clock |
| `as_of` | ISO-8601 UTC | broker data timestamp |
| `source` | str | `ibkr-gateway-readonly` |
| `account_ref` | str | masked, e.g. `U***1234`; never the full id |
| `mode` | `paper`/`live` | |
| `freshness_ttl_s` | int | consumer computes `stale` itself |
| `currency` | str | `USD` |
| `summary` | obj | `net_liq`, `cash`, `unrealized_pnl`, `open_risk` (nullable numbers) |
| `positions[]` | list | `symbol`, `sec_type`, `expiry`, `strike`, `right`, `qty` (signed), `avg_cost`, `mark`, `mark_source` (`bid_ask_mid`/`last`/`close`), `unrealized_pnl`, `multiplier` |
| `spreads[]` | list (optional) | grouped verticals: `legs` (indices), `type`, `credit`, `max_loss`, `dte` |
| `warnings[]` | list | e.g. `delayed_data`, `partial_positions` |
| `signature`, `key_id` | str | see above |
Prices per share, dollar fields per 1 lot (x100), consistent with CLAUDE.md. No order ids, no working orders, no account credentials.

## Consumer: `GET /api/portfolio`
States returned (HTTP 200, always JSON with `state`):
| `state` | Condition | UI message |
|---|---|---|
| `absent` | file missing | "No portfolio feed wired. Positions shown elsewhere are research signals, not account holdings." |
| `invalid` | JSON/schema/signature fails | "Feed rejected (signature/schema). Not displayed." (no contents echoed) |
| `stale` | `now - as_of > freshness_ttl_s` | data shown, dimmed, with age badge |
| `ok` | passes | table + freshness badge |
- Read-only open; size cap (e.g. 1 MB); strict schema validation; unknown fields ignored; HTML-escaped on render.
- Display carries the fixed footer: `MANUAL ENTRY ONLY — NOT TRANSMITTED`.
- Basic Auth and security headers apply as for all routes.

## Tests required when implemented
Absent/invalid/stale/ok states; tampered signature rejected; POST/PUT/DELETE -> 405; no files created by the read path; schema fixtures (no real account data).

## Open items
Key distribution/rotation; whether `spreads[]` grouping is done by producer or consumer; paper vs live feed paths.
