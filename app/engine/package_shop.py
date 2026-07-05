"""The Package Shop: curated, offline, hash-verified package installs.

Safety model (DESIGN.md): she experiences "installing a package", but the
shelf is a fixed allowlist, every wheel was downloaded and hash-locked on
Cyrus's machine at build time, and installs run offline (--no-index) from
the local wheels folder into THONNY's Python (where her code runs). The
live PyPI supply chain is never touched on her machine.

This module is trusted scaffold code; subprocess use here is by design and
unrelated to the L6 scanner, which governs HER code only.
"""

import hashlib
import json
import os
import subprocess


class PackageShop:
    def __init__(self, shop_path, wheels_dir, thonny_python, log):
        with open(shop_path, encoding="utf-8") as f:
            data = json.load(f)
        self.shelf = data["shelf"]
        self.hashes = data["wheel_hashes"]
        self.wheels_dir = wheels_dir
        self.thonny_python = thonny_python
        self.log = log

    def available(self, badges):
        """Shelf items whose unlock quest has been passed."""
        return [item for item in self.shelf
                if item.get("unlocked_by_badge") in (None, *badges)]

    def verify_wheels(self):
        """Every wheel present and matching its build-time SHA256.
        Returns (ok, problems). Run before EVERY install, not just once:
        a tampered wheel should never be installable."""
        problems = []
        for fname, expected in self.hashes.items():
            path = os.path.join(self.wheels_dir, fname)
            if not os.path.exists(path):
                problems.append("missing: " + fname)
                continue
            h = hashlib.sha256()
            with open(path, "rb") as f:
                for chunk in iter(lambda: f.read(1 << 20), b""):
                    h.update(chunk)
            if h.hexdigest() != expected:
                problems.append("hash mismatch: " + fname)
        return not problems, problems

    def install(self, item):
        """Install one shelf item into Thonny's Python, fully offline."""
        ok, problems = self.verify_wheels()
        if not ok:
            self.log.record("package", level="urgent",
                            action="install_refused", problems=problems)
            return False, ("The shop shelf failed its safety check, so "
                           "nothing was installed. Ask a grown-up to look "
                           "at the parent log.")
        cmd = [self.thonny_python, "-m", "pip", "install",
               "--no-index", "--find-links", self.wheels_dir,
               "--disable-pip-version-check", "--quiet",
               "%s==%s" % (item["name"], item["version"])]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True,
                                    timeout=300,
                                    creationflags=subprocess.CREATE_NO_WINDOW)
        except (OSError, subprocess.TimeoutExpired) as exc:
            self.log.record("package", level="warning",
                            action="install_error", package=item["name"],
                            detail=str(exc))
            return False, ("The shop had trouble reaching Thonny's toy "
                           "cupboard. Ask a grown-up to check the parent log.")
        if result.returncode != 0:
            self.log.record("package", level="warning",
                            action="install_failed", package=item["name"],
                            detail=result.stderr[-2000:])
            return False, ("Hmm, that didn't install cleanly. Ask a "
                           "grown-up to check the parent log.")
        self.log.record("package", action="installed",
                        package=item["name"], version=item["version"])
        return True, ("📦 %s is in your toy cupboard! Restart Thonny if "
                      "it's open, then import %s away!" %
                      (item["name"], item["import_name"]))
