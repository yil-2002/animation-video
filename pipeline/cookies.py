"""Normalise the YT_COOKIES secret into a Netscape cookies.txt that yt-dlp accepts.

Accepts: a proper Netscape file, the same text with tabs turned into spaces (copy/paste),
CRLF line endings, a missing header, or a JSON export (Cookie-Editor / EditThisCookie).
Prints only a summary – never cookie values.

python pipeline/cookies.py <raw_secret_file> <out_cookies.txt>
"""
import json
import sys
from pathlib import Path

raw = Path(sys.argv[1]).read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n").strip()
out_lines = ["# Netscape HTTP Cookie File"]
fmt = "netscape"

if raw.startswith("[") or raw.startswith("{"):
    fmt = "json"
    data = json.loads(raw)
    if isinstance(data, dict):
        data = data.get("cookies", [data])
    for c in data:
        domain = c.get("domain", "")
        include_sub = "TRUE" if domain.startswith(".") or not c.get("hostOnly", False) else "FALSE"
        exp = c.get("expirationDate") or c.get("expires") or c.get("expiry") or 0
        out_lines.append("\t".join([
            domain, include_sub, c.get("path", "/"), "TRUE" if c.get("secure") else "FALSE",
            str(int(float(exp))), c.get("name", ""), str(c.get("value", "")),
        ]))
else:
    for line in raw.split("\n"):
        s = line.strip()
        if not s or (s.startswith("#") and not s.startswith("#HttpOnly_")):
            continue
        parts = s.split("\t")
        if len(parts) < 7:  # tabs were lost when copying: split on any whitespace
            parts = s.split(None, 6)
            fmt = "netscape (tabs restored)"
        if len(parts) >= 7:
            out_lines.append("\t".join(parts[:6] + [parts[6]]))

if len(out_lines) == 1 and fmt != "json":
    # newlines were lost too: scan the token stream for
    # <domain> <TRUE|FALSE> </path> <TRUE|FALSE> <expiry> <name> <value>
    import re
    toks = raw.replace("# Netscape HTTP Cookie File", " ").replace("# HTTP Cookie File", " ").split()
    tf = {"TRUE", "FALSE"}
    i = 0
    while i + 6 < len(toks):
        d, a, pth, sec, exp = toks[i:i + 5]
        if "." in d and a in tf and pth.startswith("/") and sec in tf and re.fullmatch(r"\d+", exp):
            out_lines.append("\t".join([d, a, pth, sec, exp, toks[i + 5], toks[i + 6]]))
            i += 7
        else:
            i += 1
    fmt = "netscape (lines restored)"
if len(out_lines) == 1 and fmt != "json":
    # "name value" pairs (copied from a browser table) or a header string "a=b; c=d"
    pairs = []
    if "=" in raw and ";" in raw and raw.count("\n") < 3:
        pairs = [p.strip().split("=", 1) for p in raw.replace("\n", ";").split(";") if "=" in p]
        fmt = "header string"
    else:
        for ln in raw.split("\n"):
            t = ln.strip()
            if not t or t.startswith("#"):
                continue
            f = t.split("\t") if "\t" in t else t.split(None, 1)
            if len(f) >= 2 and "." not in f[0][:1]:
                pairs.append([f[0], f[1].split("\t")[0]])
        fmt = "name/value pairs"
    for name, value in pairs:
        secure = "TRUE"
        out_lines.append("\t".join([".youtube.com", "TRUE", "/", secure, "1893456000", name.strip(), value.strip()]))
    print("cookie names:", ", ".join(sorted(n.strip() for n, _ in pairs)))
lines_in = raw.count("\n") + 1
print(f"secret: {len(raw)} chars, {lines_in} lines")
# shape only (no values): '#' comment lines, field counts per line, which domains appear
from collections import Counter
shapes = Counter()
domains = Counter()
for ln in raw.split("\n"):
    t = ln.strip()
    if not t:
        shapes["empty"] += 1
    elif t.startswith("#") and not t.startswith("#HttpOnly_"):
        shapes["comment"] += 1
    else:
        f = t.split("\t") if "\t" in t else t.split()
        shapes[f"{len(f)} fields"] += 1
        domains[f[0].replace("#HttpOnly_", "")[-30:] if "." in f[0] else "(no domain)"] += 1
print("shape:", dict(shapes))
print("first-field domains:", dict(domains.most_common(8)))

cookies = len(out_lines) - 1
yt = sum(1 for l in out_lines[1:] if "youtube.com" in l.split("\t")[0])
Path(sys.argv[2]).write_text("\n".join(out_lines) + "\n")
print(f"cookies: format={fmt}, total={cookies}, youtube.com={yt}")
if yt == 0:
    print("::error::YT_COOKIES ichida youtube.com cookie'lari yo'q – youtube.com sahifasida turib eksport qiling.")
    sys.exit(1)
