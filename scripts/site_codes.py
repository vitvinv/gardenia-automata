#!/usr/bin/env python3
"""Turn a plain sticker code into the block stored in gardens.json.

    python scripts/site_codes.py ranunculus 6682-5488
    -> {"salt": "...", "hash": "...", "iter": 200000}

The site never stores the code itself: gardens.json keeps a random salt and
hash = PBKDF2-HMAC-SHA256(8 digits, salt, iter, 8 bytes). The root page
(garden.js) derives the same hash in the browser via crypto.subtle and compares.
Plain codes live only on the stickers and in the gitignored
.agents/codes.local.json.

With no code argument the script reads the plain code from
.agents/codes.local.json (key = slug).
"""
import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".agents" / "codes.local.json"
ITER = 200000


def digits(code):
    d = "".join(ch for ch in code if ch.isdigit())
    if len(d) != 8:
        raise SystemExit(f"site_codes: a sticker code has 8 digits, got {code!r}")
    return d


def make(code):
    salt = os.urandom(8)
    h = hashlib.pbkdf2_hmac("sha256", digits(code).encode(), salt, ITER, dklen=8)
    return {"salt": salt.hex(), "hash": h.hex(), "iter": ITER}


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    slug = sys.argv[1]
    if len(sys.argv) > 2:
        code = sys.argv[2]
    else:
        code = json.loads(LOCAL.read_text(encoding="utf-8"))[slug]
    print(json.dumps(make(code)))


if __name__ == "__main__":
    main()
