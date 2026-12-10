# Auto-deploy (`git-sync`)

Every 5 minutes: `git fetch origin main`; if `HEAD` differs, `git pull --ff-only`, restart
`creditspread-dashboard`, then verify `127.0.0.1:8765` still returns `401` without credentials and
rejects POST (`405` with credentials, `401`/`405` without).

## Guards (script aborts, changes nothing, exits non-zero)
- Local `HEAD` is not an ancestor of `origin/main` (diverged/ahead), or tracked files are modified.
- Incoming commits touch protected paths (`data/`, `*events.jsonl`, `*.env`, `*frozen*`; override `PROTECTED_RE`).
  Frozen artifacts and `events.jsonl` are therefore never changed by a deploy; untracked runtime data is untouched by `--ff-only`.
- `events.jsonl` is only hashed (read-only) before/after. `/etc/creditspread/*.env` is never read or written.
- `flock` prevents overlapping runs. No orders, no manual-entry changes (Rule 8 stays manual); the script holds no write path to research data.
- No automatic rollback (nothing destructive); a failed verification fails the unit and prints the manual rollback command.

## Install (one time, on the EC2 host, as root)
```bash
id creditspread >/dev/null 2>&1 || useradd -r -d /opt/creditspread -s /usr/sbin/nologin creditspread
# repo must be owned by that user and use a read-only deploy key / HTTPS read token for origin
chown -R creditspread: /opt/creditspread/.git   # do NOT chown data/ or /etc/creditspread

# allow ONLY the dashboard restart
echo 'creditspread ALL=(root) NOPASSWD: /usr/bin/systemctl restart creditspread-dashboard' > /etc/sudoers.d/creditspread-sync
chmod 440 /etc/sudoers.d/creditspread-sync && visudo -cf /etc/sudoers.d/creditspread-sync

# optional: dedicated check account so the 405 test can run authenticated (a separate low-privilege Basic Auth user)
install -m 0600 -o creditspread -g creditspread /dev/null /etc/creditspread/healthcheck.auth
printf 'USER=healthcheck\nPASS=CHANGE_ME\n' > /etc/creditspread/healthcheck.auth

cp /opt/creditspread/deploy/systemd/creditspread-git-sync.{service,timer} /etc/systemd/system/
systemctl daemon-reload && systemctl enable --now creditspread-git-sync.timer
```
The user must be able to write `.git` and tracked files under `/opt/creditspread` (but not `data/`).

## Operate
```bash
systemctl list-timers creditspread-git-sync.timer
journalctl -u creditspread-git-sync -n 50 --no-pager
sudo -u creditspread /opt/creditspread/deploy/git-sync.sh   # manual run
```
