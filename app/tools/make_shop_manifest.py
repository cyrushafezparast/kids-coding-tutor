"""Build-time tool (runs on Cyrus's machine only): generates shop.json with
the curated shelf + SHA256 lockfile of every wheel in wheels/."""

import hashlib
import json
import os

APP = os.path.join(os.path.dirname(__file__), "..")
WHEELS = os.path.join(APP, "wheels")

SHELF = [
    {"name": "pyfiglet", "version": "1.0.4", "import_name": "pyfiglet",
     "emoji": "🔠", "unlocked_by_badge": "Puzzle Solver",
     "blurb": "Turns words into GIANT letter-art banners. Instant wow."},
    {"name": "cowsay", "version": "6.1", "import_name": "cowsay",
     "emoji": "🐮", "unlocked_by_badge": "Puzzle Solver",
     "blurb": "A cow that says whatever you tell it to. And a dragon. And a T-rex."},
    {"name": "rich", "version": "15.0.0", "import_name": "rich",
     "emoji": "🌈", "unlocked_by_badge": "Puzzle Solver",
     "blurb": "Colours, tables and sparkle for your printing."},
    {"name": "pgzero", "version": "1.2.1", "import_name": "pgzrun",
     "emoji": "🎮", "unlocked_by_badge": "Shopper",
     "blurb": "THE game maker. Real windows, real graphics, real games."},
    {"name": "guizero", "version": "1.6.0", "import_name": "guizero",
     "emoji": "🪟", "unlocked_by_badge": "Shopper",
     "blurb": "Build real apps with buttons and boxes, like the ones grown-ups use."},
]

hashes = {}
for fname in sorted(os.listdir(WHEELS)):
    if not fname.endswith(".whl"):
        continue
    h = hashlib.sha256()
    with open(os.path.join(WHEELS, fname), "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    hashes[fname] = h.hexdigest()

out = os.path.join(APP, "shop.json")
with open(out, "w", encoding="utf-8") as f:
    json.dump({"shelf": SHELF, "wheel_hashes": hashes}, f, indent=1,
              ensure_ascii=False)
print("wrote %s with %d shelf items, %d wheel hashes" %
      (out, len(SHELF), len(hashes)))
