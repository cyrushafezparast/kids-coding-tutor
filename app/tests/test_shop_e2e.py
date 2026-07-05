"""End-to-end Package Shop test on the dev machine: installs pyfiglet from
the local wheel shelf into Thonny's bundled Python, offline, then imports it
there to prove it landed. Requires Thonny 4.1.7 installed."""

import json
import os
import subprocess
import sys
import tempfile

APP = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, APP)

from engine.package_shop import PackageShop  # noqa: E402
from engine.parent_log import ParentLog  # noqa: E402

thonny_py = os.path.expandvars(r"%LOCALAPPDATA%\Programs\Thonny\python.exe")
assert os.path.exists(thonny_py), "Thonny not installed"

log = ParentLog(tempfile.mkdtemp())
shop = PackageShop(os.path.join(APP, "shop.json"),
                   os.path.join(APP, "wheels"), thonny_py, log)

ok, problems = shop.verify_wheels()
assert ok, problems
print("shelf verification: OK (10 wheels)")

item = next(i for i in shop.shelf if i["name"] == "pyfiglet")
ok, message = shop.install(item)
assert ok, message
print("install: OK ->", message[:60])

# Prove it: import inside THONNY's python and use it.
r = subprocess.run([thonny_py, "-c",
                    "import pyfiglet; print(pyfiglet.figlet_format('OK')[:20])"],
                   capture_output=True, text=True, timeout=60)
assert r.returncode == 0, r.stderr
print("import in Thonny's Python: OK")

# Tamper check: corrupt a wheel copy in a temp shelf, expect refusal.
import shutil
tmp_shelf = tempfile.mkdtemp()
for f in os.listdir(os.path.join(APP, "wheels")):
    shutil.copy(os.path.join(APP, "wheels", f), tmp_shelf)
victim = sorted(os.listdir(tmp_shelf))[0]
with open(os.path.join(tmp_shelf, victim), "ab") as f:
    f.write(b"tampered")
shop2 = PackageShop(os.path.join(APP, "shop.json"), tmp_shelf, thonny_py, log)
ok, message = shop2.install(item)
assert not ok and "safety check" in message, (ok, message)
print("tampered wheel refused: OK")

# The refusal must be loud in the parent log.
with open(log.jsonl_path, encoding="utf-8") as f:
    entries = [json.loads(line) for line in f]
assert any(e["level"] == "urgent" and e.get("action") == "install_refused"
           for e in entries)
print("urgent parent-log flag: OK")

print("SHOP END-TO-END: ALL OK")
