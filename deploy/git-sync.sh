#!/usr/bin/env bash
# Safe auto-deploy: fast-forward /opt/creditspread to origin/main, restart the dashboard, re-verify its security posture.
# Read-only toward research data: never touches data/, events.jsonl, frozen artifacts or /etc/creditspread/*.env.
# Run by creditspread-git-sync.timer every 5 minutes. See deploy/README.md.
set -euo pipefail
umask 077

REPO_DIR="${REPO_DIR:-/opt/creditspread}"
REMOTE="${REMOTE:-origin}"
BRANCH="${BRANCH:-main}"
SERVICE="${SERVICE:-creditspread-dashboard}"
BASE_URL="${BASE_URL:-http://127.0.0.1:8765}"
# Optional root/deploy-user-only file with two lines: USER=... and PASS=... (a dedicated read-only check account).
HEALTH_AUTH_FILE="${HEALTH_AUTH_FILE:-/etc/creditspread/healthcheck.auth}"
# Incoming commits touching these paths (ERE, matched on repo-relative paths) abort the deploy: research data is immutable.
PROTECTED_RE="${PROTECTED_RE:-^(data/|.*events\.jsonl$|.*\.env$|.*frozen.*)}"
# Runtime file whose bytes must be identical before and after a deploy (hash only; never written).
EVENTS_FILE="${EVENTS_FILE:-$REPO_DIR/data/forward/d1f/events.jsonl}"

log() { printf '%s git-sync: %s\n' "$(date -u +%FT%TZ)" "$*"; }
die() { log "ERROR: $*"; exit 1; }

command -v curl >/dev/null || die "curl not installed"
cd "$REPO_DIR" || die "cannot cd to $REPO_DIR"

exec 9>"/tmp/creditspread-git-sync.lock"
flock -n 9 || { log "another sync is running; skipping"; exit 0; }

hash_events() { [[ -f "$EVENTS_FILE" ]] && sha256sum "$EVENTS_FILE" | cut -d' ' -f1 || echo "absent"; }

git fetch --quiet --no-tags "$REMOTE" "$BRANCH"
OLD="$(git rev-parse HEAD)"
NEW="$(git rev-parse "$REMOTE/$BRANCH")"
[[ "$OLD" == "$NEW" ]] && exit 0

# Preconditions: strictly fast-forward, clean tracked tree, no protected paths in the incoming diff.
git merge-base --is-ancestor "$OLD" "$NEW" || die "local HEAD $OLD is not an ancestor of $REMOTE/$BRANCH (diverged/ahead); refusing"
git diff --quiet HEAD -- || die "tracked files have local modifications; refusing to pull"
if git diff --name-only "$OLD" "$NEW" | grep -Eq "$PROTECTED_RE"; then
  git diff --name-only "$OLD" "$NEW" | grep -E "$PROTECTED_RE" | sed 's/^/  protected: /'
  die "incoming commits touch protected paths; refusing (review and deploy manually)"
fi

EV_BEFORE="$(hash_events)"
log "updating $OLD -> $NEW"
git pull --ff-only --quiet "$REMOTE" "$BRANCH"
[[ "$(git rev-parse HEAD)" == "$NEW" ]] || die "HEAD != $NEW after pull"

[[ "$(hash_events)" == "$EV_BEFORE" ]] || log "WARNING: events.jsonl hash changed during deploy (may be live appends by the app; sync never writes it)"

log "restarting $SERVICE"
sudo -n systemctl restart "$SERVICE" || die "restart failed"

# Wait for the listener (any HTTP status counts as up).
up=0
for _ in $(seq 1 30); do
  code="$(curl -s -o /dev/null -m 3 -w '%{http_code}' "$BASE_URL/" || true)"
  [[ "$code" != "000" ]] && { up=1; break; }
  sleep 1
done
[[ $up -eq 1 ]] || die "dashboard did not come up on $BASE_URL after restart (deployed $NEW)"

fail=0
check() { # name expected actual
  if [[ "$3" == "$2" ]]; then log "OK   $1 -> $3"; else log "FAIL $1: expected $2, got $3"; fail=1; fi
}
check "GET / without auth" 401 "$(curl -s -o /dev/null -m 5 -w '%{http_code}' "$BASE_URL/" || true)"
# Unauthenticated POST must never succeed: 401 (auth first) or 405 are both acceptable.
pcode="$(curl -s -o /dev/null -m 5 -w '%{http_code}' -X POST "$BASE_URL/" || true)"
if [[ "$pcode" == "401" || "$pcode" == "405" ]]; then log "OK   POST / without auth -> $pcode"; else log "FAIL POST / without auth: got $pcode"; fail=1; fi

if [[ -r "$HEALTH_AUTH_FILE" ]]; then
  HC_USER="$(sed -n 's/^USER=//p' "$HEALTH_AUTH_FILE" | head -1)"
  HC_PASS="$(sed -n 's/^PASS=//p' "$HEALTH_AUTH_FILE" | head -1)"
  # Credentials passed via stdin config, not argv, so they never appear in `ps`.
  authcode() { printf 'user = "%s:%s"\n' "$HC_USER" "$HC_PASS" | curl -s -o /dev/null -m 5 -w '%{http_code}' -K - "$@" || true; }
  check "GET / with auth" 200 "$(authcode "$BASE_URL/")"
  check "POST / with auth (GET-only)" 405 "$(authcode -X POST "$BASE_URL/")"
else
  log "NOTE: $HEALTH_AUTH_FILE not readable; skipped authenticated 405 check"
fi

[[ $fail -eq 0 ]] || die "security verification FAILED after deploying $NEW (previous: $OLD). Investigate; consider: git -C $REPO_DIR checkout --detach $OLD && sudo systemctl restart $SERVICE"
log "deploy of $NEW complete and verified"
