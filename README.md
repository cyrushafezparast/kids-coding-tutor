# Pip's Coding Workshop 🐣

A self-contained "learn to code" tutor for kids (around age 10). A friendly
character called Pip guides your child through 14 quests, from their very
first line of Python to building real games and apps, with badges along the
way.

**Everything runs on your own computer.** No accounts, no subscriptions, no
chat with the internet. The AI tutor is a small model that lives entirely on
the machine.

## Installing (for parents)

You need: a Windows 10/11 computer with 8 GB+ memory, about 8 GB of free
disk space, and internet for the setup itself (about 15 minutes).

1. Click the green **Code** button at the top of this page → **Download ZIP**
2. Right-click the downloaded file → **Extract All**
3. Open the extracted folder, then the `installer` folder
4. Double-click **`setup.bat`** and follow the friendly blue text
5. When it finishes, read **`PARENT_GUIDE.txt`** (5 minutes, worth it — it
   explains what this can and cannot protect against, and where to find
   the activity log it keeps for you)

Your child starts by opening the **Pip's Coding Workshop** shortcut on the
desktop. Pip takes it from there.

> **"Windows protected your PC"?** Small apps from individuals (rather than
> big companies) trigger this warning. Click **More info → Run anyway**.
> It only asks the first time.

## What's in the box

- **The Workshop app** — lessons, the Pip tutor, badge wall, and a
  safety-checked Package Shop
- **Thonny** — a beginner-friendly code editor where your child writes real
  Python
- **Ollama** — runs the tutor's AI brain locally
- **14 quests** — print → variables → talking programs → choices → loops →
  turtle art → functions → lists → a big project → puzzles → packages →
  a real video game → apps with buttons → a grand finale build

## Safety design (short version)

The tutor only talks about coding. Personal or upsetting topics get a kind,
fixed response that points to a trusted grown-up — the AI never handles
those. Everything the AI says passes a safety filter before the child sees
it. Every program the child writes is safety-scanned. Package installs come
only from a fingerprint-locked shelf verified before every install. A local
activity log is kept for parents. Nothing auto-updates.

The honest limits are in `installer/PARENT_GUIDE.txt`. Read them.

## For developers

Source lives in `app/` (stdlib-only Python: Tkinter UI over a deterministic
engine; the model is an OpenAI-compatible endpoint set in `config.json`).
Tests: `python app/tests/test_safety.py` (and siblings). To rebuild the exe:
`pyinstaller --noconfirm --windowed --name PipsCodingWorkshop --add-data
"lessons;lessons" --add-data "config.json;." --add-data "shop.json;."
tutor.py` from `app/`. Shelf wheels: `pip download --dest wheels
--only-binary=:all: --python-version 3.10 --platform win_amd64
--implementation cp pgzero pygame pyfiglet cowsay rich guizero`, then
`python tools/make_shop_manifest.py` (Thonny 4.1.7 bundles Python 3.10 —
see the comment pinned in `installer/install.ps1` before changing that).
