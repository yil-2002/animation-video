#!/usr/bin/env bash
# Project vault: the private materials live in git only as vault.enc.
#
#   scripts/vault.sh lock     plaintext files -> vault.enc (no-op when nothing changed)
#   scripts/vault.sh unlock   vault.enc -> plaintext files (refuses to overwrite local edits; --force to do it)
#   scripts/vault.sh lock-state  (CI) put only the local state/ into vault.enc, keep its other files
#   scripts/vault.sh check    vault.enc opens with the key, and no vault path is tracked by git in plaintext
#
# Crypto: tar.gz -> openssl enc -aes-256-cbc -pbkdf2 -iter 200000 -salt (SHA-256), then HMAC-SHA256 over the
# ciphertext (encrypt-then-MAC, separate key derived from VAULT_KEY) appended as a 32-byte trailer.
# The key: env VAULT_KEY (GitHub secret), otherwise the VAULT_KEY= line of the repo's .env (git-ignored).
# It is never put on a command line (openssl reads it with -pass env:, python from the environment).
set -euo pipefail
export LC_ALL=C  # comm/sort agree with Python's code-point order

ROOT=$(cd "$(dirname "$0")/.." && pwd)
VAULT="$ROOT/vault.enc"
ITER=200000
# Keep in sync with the "vault" block in .gitignore.
PATHS=(
  pipeline/style.md
  pipeline/rules.md
  pipeline/config.json
  pipeline/sources_policy.json
  state
  video/public/brand
  video/public/music
)

die() { echo "vault: $*" >&2; exit 1; }

OPENSSL=${OPENSSL:-}
if [ -z "$OPENSSL" ]; then
  for c in /opt/homebrew/bin/openssl /usr/local/opt/openssl@3/bin/openssl openssl; do
    command -v "$c" >/dev/null 2>&1 && { OPENSSL=$(command -v "$c"); break; }
  done
fi
[ -n "$OPENSSL" ] || die "openssl not found"
"$OPENSSL" version | grep -q '^OpenSSL [3-9]' || die "need OpenSSL 3+ (LibreSSL is not supported): $OPENSSL"
PY=$(command -v python3) || die "python3 not found"

load_key() {
  if [ -z "${VAULT_KEY:-}" ] && [ -f "$ROOT/.env" ]; then
    VAULT_KEY=$(sed -n 's/^[[:space:]]*VAULT_KEY[[:space:]]*=[[:space:]]*//p' "$ROOT/.env" | tail -1 | tr -d '\r' | sed -e 's/^["'\'']//' -e 's/["'\'']$//')
  fi
  [ -n "${VAULT_KEY:-}" ] || die "VAULT_KEY is not set (GitHub secret, or VAULT_KEY= in $ROOT/.env)"
  [ ${#VAULT_KEY} -ge 32 ] || die "VAULT_KEY is too short (need 32+ characters)"
  export VAULT_KEY
}

TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
umask 077

# HMAC helpers: MAC key = PBKDF2-SHA256(VAULT_KEY, "vault-mac:" + salt, 200k); key read from the environment
mac_append() {  # $1 = ciphertext file -> writes $1 + mac to $2
  "$PY" -I - "$1" "$2" <<'EOF'
import hashlib, hmac, os, sys
def mac_key(ct):  # PBKDF2 like the cipher key, own label + the ciphertext's random salt
    if ct[:8] != b"Salted__": sys.exit("vault: vault.enc is not an openssl salted file")
    return hashlib.pbkdf2_hmac("sha256", os.environb[b"VAULT_KEY"], b"vault-mac:" + ct[8:16], 200000, 32)
data = open(sys.argv[1], "rb").read()
open(sys.argv[2], "wb").write(data + hmac.new(mac_key(data), data, hashlib.sha256).digest())
EOF
}
mac_strip() {  # $1 = vault file -> verified ciphertext to $2
  "$PY" -I - "$1" "$2" <<'EOF'
import hashlib, hmac, os, sys
def mac_key(ct):  # PBKDF2 like the cipher key, own label + the ciphertext's random salt
    if ct[:8] != b"Salted__": sys.exit("vault: vault.enc is not an openssl salted file")
    return hashlib.pbkdf2_hmac("sha256", os.environb[b"VAULT_KEY"], b"vault-mac:" + ct[8:16], 200000, 32)
blob = open(sys.argv[1], "rb").read()
data, tag = blob[:-32], blob[-32:]
if len(blob) < 48 or not hmac.compare_digest(tag, hmac.new(mac_key(data), data, hashlib.sha256).digest()):
    sys.exit("vault: wrong VAULT_KEY or vault.enc was modified (HMAC check failed)")
open(sys.argv[2], "wb").write(data)
EOF
}

# manifest of a tree: "path<TAB>sha256" for every regular file under the vault paths
manifest() {  # $1 = root dir
  "$PY" -I - "$1" "${PATHS[@]}" <<'EOF'
import hashlib, os, sys
root, paths = sys.argv[1], sys.argv[2:]
out = []
for p in paths:
    full = os.path.join(root, p)
    files = [full] if os.path.isfile(full) else [os.path.join(d, f) for d, _, fs in os.walk(full) for f in fs]
    for f in files:
        if os.path.basename(f) == ".DS_Store" or not os.path.isfile(f):
            continue
        out.append(f"{os.path.relpath(f, root)}\t{hashlib.sha256(open(f, 'rb').read()).hexdigest()}")
print("\n".join(sorted(out)))
EOF
}

decrypt_to() {  # $1 = dir to extract into
  [ -f "$VAULT" ] || die "no vault.enc in $ROOT"
  mac_strip "$VAULT" "$TMP/ct"
  "$OPENSSL" enc -d -aes-256-cbc -pbkdf2 -iter "$ITER" -md sha256 -pass env:VAULT_KEY -in "$TMP/ct" -out "$TMP/plain.tgz" 2>/dev/null \
    || die "decryption failed (wrong VAULT_KEY?)"
  # only relative paths inside the vault list may come out
  "$PY" -I - "$TMP/plain.tgz" "${PATHS[@]}" <<'EOF'
import sys, tarfile
allowed = sys.argv[2:]
with tarfile.open(sys.argv[1]) as t:
    for m in t.getmembers():
        n = m.name[2:] if m.name.startswith("./") else m.name
        if n.startswith("/") or ".." in n.split("/") or not (m.isfile() or m.isdir()) \
                or not any(n == a or n.startswith(a + "/") for a in allowed):
            sys.exit(f"vault: refusing unexpected archive entry {m.name!r}")
EOF
  mkdir -p "$1"
  tar -xzf "$TMP/plain.tgz" -C "$1"
}

cmd_lock() {
  load_key
  local present=()
  for p in "${PATHS[@]}"; do [ -e "$ROOT/$p" ] && present+=("$p"); done
  [ ${#present[@]} -gt 0 ] || die "nothing to lock (no vault paths exist; run unlock first?)"
  if [ -f "$VAULT" ]; then
    decrypt_to "$TMP/old"
    local now old; now=$(manifest "$ROOT"); old=$(manifest "$TMP/old")
    if [ "$now" = "$old" ]; then echo "vault: unchanged"; return; fi
    # a file the vault has but the work tree lacks usually means unlock never ran: do not wipe it from the vault
    local gone; gone=$(comm -23 <(echo "$old" | cut -f1) <(echo "$now" | cut -f1))
    if [ -n "$gone" ] && [ "${1:-}" != "--force" ]; then
      die "these vault files are missing locally (unlock first, or lock --force to drop them):
$gone"
    fi
  fi
  encrypt_dir "$ROOT" "${present[@]}"
}

encrypt_dir() {  # $1 = root dir, rest = vault paths under it -> vault.enc
  local dir=$1; shift
  (cd "$dir" && COPYFILE_DISABLE=1 tar --exclude .DS_Store -czf "$TMP/new.tgz" "$@")
  "$OPENSSL" enc -aes-256-cbc -pbkdf2 -iter "$ITER" -md sha256 -salt -pass env:VAULT_KEY -in "$TMP/new.tgz" -out "$TMP/new.ct"
  mac_append "$TMP/new.ct" "$TMP/new.enc"
  mv "$TMP/new.enc" "$VAULT"
  chmod 644 "$VAULT"
  echo "vault: locked $# paths -> vault.enc ($(wc -c < "$VAULT" | tr -d ' ') bytes)"
}

# CI: vault.enc is the latest one from origin/main; only the run's state/ goes into it, every other vault file
# (config.json, style.md, rules.md, ...) stays as it is upstream, so edits pushed during the run survive.
cmd_lock_state() {
  load_key
  [ -d "$ROOT/state" ] || die "no state/ to lock"
  decrypt_to "$TMP/base"
  local before; before=$(manifest "$TMP/base")
  rm -rf "$TMP/base/state"
  (cd "$ROOT" && tar -cf - --exclude .DS_Store state) | (cd "$TMP/base" && tar -xf -)
  if [ "$(manifest "$TMP/base")" = "$before" ]; then echo "vault: state unchanged"; return; fi
  local present=()
  for p in "${PATHS[@]}"; do [ -e "$TMP/base/$p" ] && present+=("$p"); done
  encrypt_dir "$TMP/base" "${present[@]}"
}

cmd_unlock() {
  load_key
  decrypt_to "$TMP/new"
  if [ "${1:-}" != "--force" ]; then
    local have; have=$(manifest "$ROOT")
    if [ -n "$have" ] && [ "$have" != "$(manifest "$TMP/new")" ]; then
      # local files that differ from the vault: keep them unless --force
      local diffs; diffs=$(comm -23 <(echo "$have") <(manifest "$TMP/new") | cut -f1)
      [ -z "$diffs" ] || die "local files differ from vault.enc (lock them, or unlock --force to overwrite):
$diffs"
    fi
  fi
  (cd "$TMP/new" && tar -cf - .) | (cd "$ROOT" && tar -xf -)
  echo "vault: unlocked into $ROOT"
}

cmd_check() {
  load_key
  decrypt_to "$TMP/chk"
  local n; n=$(manifest "$TMP/chk" | grep -c . || true)
  local tracked; tracked=$(cd "$ROOT" && git ls-files -- "${PATHS[@]}" 2>/dev/null || true)
  [ -z "$tracked" ] || die "plaintext vault files are tracked by git:
$tracked"
  echo "vault: ok ($n files, none tracked in plaintext)"
}

# one file (a stocked lecture's audio) sealed with the same cipher + HMAC as vault.enc: it can sit in a public
# GitHub release, only VAULT_KEY opens it
cmd_seal() {  # $1 plaintext file -> $2 sealed file
  [ -f "${1:-}" ] && [ -n "${2:-}" ] || die "usage: seal <in> <out>"
  load_key
  "$OPENSSL" enc -aes-256-cbc -pbkdf2 -iter "$ITER" -md sha256 -salt -pass env:VAULT_KEY -in "$1" -out "$TMP/f.ct"
  mac_append "$TMP/f.ct" "$2"
}
cmd_open() {  # $1 sealed file -> $2 plaintext file (HMAC checked first)
  [ -f "${1:-}" ] && [ -n "${2:-}" ] || die "usage: open <in> <out>"
  load_key
  mac_strip "$1" "$TMP/f.ct"
  "$OPENSSL" enc -d -aes-256-cbc -pbkdf2 -iter "$ITER" -md sha256 -pass env:VAULT_KEY -in "$TMP/f.ct" -out "$2" \
    || die "open: decryption failed"
}

case "${1:-}" in
  lock) cmd_lock "${2:-}" ;;
  lock-state) cmd_lock_state ;;
  unlock) cmd_unlock "${2:-}" ;;
  check) cmd_check ;;
  seal) cmd_seal "${2:-}" "${3:-}" ;;
  open) cmd_open "${2:-}" "${3:-}" ;;
  *) echo "usage: $0 lock [--force] | lock-state | unlock [--force] | check | seal <in> <out> | open <in> <out>" >&2; exit 2 ;;
esac
