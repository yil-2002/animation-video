#!/usr/bin/env bash
# Mac lecture-stock worker (launchd com.siroat.stockworker, every 6 h): YouTube blocks GitHub's IPs, so the Mac
# (home IP, no cookies, bgutil PO token) keeps the lecture stock full:
#   own clone ~/siroat-flow/stock-worker (never touches the dev checkout) -> latest main + vault
#   -> pipeline/stock.py mac-fill (best topic first, m4a, sealed with VAULT_KEY into the 'lecture-stock' release)
#   -> state/stock.json into vault.enc (lock-state on top of the newest vault) -> push to main.
# Problems are logged and left as an alert for Telegram (mac/alerts on flow-jobs, forwarded by the Reel workflow).
set -uo pipefail
BASE="$HOME/siroat-flow"
MAIN="$BASE/animation-video"   # holds the VAULT_KEY= line in its git-ignored .env
CLONE="$BASE/stock-worker"
POT="$BASE/tools/bgutil-ytdlp-pot-provider/server/build/main.js"
REPO="https://github.com/yil-2002/animation-video.git"
export PATH="$BASE/stock-venv/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"
TARGET="${1:-}"
log() { echo "$(date '+%F %T') stock-worker: $*"; }

alert() {  # Telegram via the Reel workflow (the Mac has no bot token)
  log "ALERT: $*"
  local d="$BASE/flow-jobs/mac/alerts"
  mkdir -p "$d" 2>/dev/null && echo "$(date '+%F %T') Mac stock worker: $*" > "$d/$(date +%Y%m%d-%H%M%S)-stock.txt"
}

LOCK="$BASE/.stock-worker.lock.d"  # macOS has no flock: mkdir is atomic
if ! mkdir "$LOCK" 2>/dev/null; then
  [ -n "$(find "$LOCK" -maxdepth 0 -mmin +240 2>/dev/null)" ] || { log "already running"; exit 0; }
  log "stale lock removed"
fi

# the key never reaches argv or the log: read from the .env line into the environment
VAULT_KEY=$(sed -n 's/^[[:space:]]*VAULT_KEY[[:space:]]*=[[:space:]]*//p' "$MAIN/.env" 2>/dev/null | tail -1 | tr -d '\r' \
  | sed -e 's/^["'\'']//' -e 's/["'\'']$//')
[ -n "$VAULT_KEY" ] || { alert "VAULT_KEY topilmadi ($MAIN/.env)"; rmdir "$LOCK"; exit 1; }
export VAULT_KEY

[ -d "$CLONE/.git" ] || git clone -q "$REPO" "$CLONE" || { alert "clone failed"; exit 1; }
cd "$CLONE" || exit 1
git fetch -q origin main && git reset -q --hard origin/main || { alert "git fetch failed (internet?)"; exit 1; }
bash scripts/vault.sh unlock --force >/dev/null || { alert "vault unlock failed"; exit 1; }

started=
trap cleanup EXIT
if ! curl -s -o /dev/null http://127.0.0.1:4416/ping; then
  node "$POT" >"$BASE/tools/pot-server.log" 2>&1 &
  started=$!
  for _ in $(seq 1 20); do curl -s -o /dev/null http://127.0.0.1:4416/ping && break; sleep 1; done
fi
cleanup() { [ -n "$started" ] && kill "$started" 2>/dev/null; rmdir "$LOCK" 2>/dev/null; }
trap cleanup EXIT

fail="$(mktemp)"
log "fill start"
STOCK_FAIL_FILE="$fail" python3 pipeline/stock.py mac-fill $TARGET
rc=$?
[ -s "$fail" ] && alert "yuklash muammosi: $(cat "$fail")"
[ $rc -eq 0 ] || alert "stock.py mac-fill exit $rc"
cp state/stock.json "$BASE/.stock.json.new" 2>/dev/null || { log "no stock list"; exit 0; }

ok=
for i in 1 2 3; do
  git fetch -q origin main && git reset -q --hard origin/main
  bash scripts/vault.sh unlock --force >/dev/null   # the newest state (CI marks processed lectures) ...
  cp "$BASE/.stock.json.new" state/stock.json       # ... plus only our stock list
  bash scripts/vault.sh lock-state && bash scripts/vault.sh check >/dev/null || { alert "vault lock failed"; break; }
  git add vault.enc
  if git diff --cached --quiet; then ok=1; break; fi
  git -c user.name="stock-worker" -c user.email="stock-worker@users.noreply.github.com" commit -qm "lecture stock (vault)"
  git push -q origin HEAD:main && { ok=1; break; }
  sleep 5
done
[ -n "$ok" ] || alert "vault.enc push failed"
rm -f "$fail" "$BASE/.stock.json.new"
log "done: $(python3 -c "import json;print(len(json.load(open('state/stock.json'))))" 2>/dev/null) lectures in the list"
