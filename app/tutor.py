"""Pip's Coding Workshop — the child-facing app.

Thin Tkinter shell over engine.session.TutorSession. All logic, filtering,
and state live in the engine; this file only draws and dispatches.
Stdlib only.
"""

import json
import os
import sys
import threading
import tkinter as tk
from tkinter import scrolledtext, filedialog, messagebox

if getattr(sys, "frozen", False):
    # PyInstaller: bundled read-only data vs writable dir next to the exe.
    BUNDLE_DIR = sys._MEIPASS
    APP_DIR = os.path.dirname(sys.executable)
else:
    BUNDLE_DIR = APP_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, APP_DIR)

from engine.session import TutorSession  # noqa: E402
from engine.package_shop import PackageShop  # noqa: E402

COLORS = {
    "bg": "#f4f7fb", "sidebar": "#e8eef7", "pip": "#1a6b3c",
    "child": "#1d4ed8", "system": "#7c3aed", "button": "#2563eb",
}


class TutorApp:
    def __init__(self, root):
        self.root = root
        root.title("Pip's Coding Workshop 🐣")
        root.geometry("980x680")
        root.configure(bg=COLORS["bg"])

        # A config.json next to the exe (parent-editable) wins over the
        # bundled default.
        root.minsize(840, 560)

        cfg_path = os.path.join(APP_DIR, "config.json")
        if not os.path.exists(cfg_path):
            cfg_path = os.path.join(BUNDLE_DIR, "config.json")
        with open(cfg_path, encoding="utf-8") as f:
            self.config = json.load(f)

        data_dir = os.path.join(APP_DIR, self.config["data_dir"])
        os.makedirs(data_dir, exist_ok=True)
        self.workspace = os.path.join(
            os.path.expanduser("~"), "Desktop", self.config["workspace_dir"])
        os.makedirs(self.workspace, exist_ok=True)

        self.session = TutorSession(
            self.config, os.path.join(BUNDLE_DIR, "lessons"),
            os.path.join(data_dir, "progress.json"), data_dir)

        # Package Shop needs the wheel cache (next to the exe, placed by the
        # installer) and Thonny's Python (set in config by the installer).
        shop_json = os.path.join(BUNDLE_DIR, "shop.json")
        wheels = os.path.join(APP_DIR, "wheels")
        thonny_py = os.path.expandvars(self.config.get("thonny_python", ""))
        if (os.path.exists(shop_json) and os.path.isdir(wheels)
                and os.path.exists(thonny_py)):
            self.shop = PackageShop(shop_json, wheels, thonny_py,
                                    self.session.log)
        else:
            self.shop = None

        self._build_ui()
        info = self.session.begin()
        self._start_session(info)
        root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ------------------------------------------------------------------ UI --

    def _build_ui(self):
        main = tk.Frame(self.root, bg=COLORS["bg"])
        main.pack(fill="both", expand=True)

        # Sidebar packs FIRST: Tk clips later-packed widgets when the window
        # shrinks, so this order keeps the buttons alive at half-screen and
        # lets the chat pane absorb the squeeze instead.
        side = tk.Frame(main, bg=COLORS["sidebar"], width=250)
        side.pack(side="right", fill="y", padx=(6, 12), pady=12)
        side.pack_propagate(False)

        # Chat pane
        left = tk.Frame(main, bg=COLORS["bg"])
        left.pack(side="left", fill="both", expand=True, padx=(12, 6), pady=12)

        self.chat = scrolledtext.ScrolledText(
            left, wrap="word", state="disabled", font=("Segoe UI", 12),
            bg="white", relief="flat", padx=10, pady=10)
        self.chat.pack(fill="both", expand=True)
        for tag, color in [("pip", COLORS["pip"]), ("child", COLORS["child"]),
                           ("system", COLORS["system"])]:
            self.chat.tag_configure(tag, foreground=color,
                                    font=("Segoe UI", 12, "bold"))
        self.chat.tag_configure("code", font=("Consolas", 11),
                                background="#f1f5f9")

        entry_row = tk.Frame(left, bg=COLORS["bg"])
        entry_row.pack(fill="x", pady=(8, 0))
        self.entry = tk.Entry(entry_row, font=("Segoe UI", 12))
        self.entry.pack(side="left", fill="x", expand=True, ipady=6)
        self.entry.bind("<Return>", lambda e: self._send())
        tk.Button(entry_row, text="Send", command=self._send,
                  bg=COLORS["button"], fg="white",
                  font=("Segoe UI", 11, "bold"), padx=16).pack(
            side="left", padx=(8, 0))

        self.quest_label = tk.Label(side, text="", bg=COLORS["sidebar"],
                                    font=("Segoe UI", 13, "bold"),
                                    wraplength=220, justify="left")
        self.quest_label.pack(anchor="w", padx=14, pady=(14, 4))
        self.badge_label = tk.Label(side, text="", bg=COLORS["sidebar"],
                                    font=("Segoe UI", 11), wraplength=220,
                                    justify="left")
        self.badge_label.pack(anchor="w", padx=14, pady=(0, 12))

        self.action_btn = tk.Button(side, text="Continue ➜",
                                    command=self._action,
                                    bg=COLORS["button"], fg="white",
                                    font=("Segoe UI", 12, "bold"), pady=8)
        self.action_btn.pack(fill="x", padx=14, pady=6)
        tk.Button(side, text="🛡️ Check my program!",
                  command=self._check_code_dialog,
                  font=("Segoe UI", 11), pady=6).pack(fill="x", padx=14, pady=6)
        tk.Button(side, text="🛍️ Package Shop",
                  command=self._open_shop,
                  font=("Segoe UI", 11), pady=6).pack(fill="x", padx=14, pady=6)
        tk.Button(side, text="👋 I'm done for today",
                  command=self._on_close,
                  font=("Segoe UI", 11), pady=6).pack(
            side="bottom", fill="x", padx=14, pady=14)

    def _say(self, who, text, tag=None):
        self.chat.configure(state="normal")
        if who:
            self.chat.insert("end", who + "\n", tag or "pip")
        self.chat.insert("end", text + "\n\n")
        self.chat.configure(state="disabled")
        self.chat.see("end")

    # ------------------------------------------------------------ session --

    def _start_session(self, info):
        self._refresh_sidebar()
        if info["quest"] is None:
            self._say("Pip 🐣", "You finished the whole course! Workshop "
                      "mode is coming in the next update. For now: free "
                      "chat! Ask me anything about your projects.")
            return
        self.warmup = list(info["warmup"])
        if self.warmup:
            self._say("Pip 🐣", "Welcome back! Quick warm-up before we "
                      "start (%d questions), then straight to the fun." %
                      len(self.warmup))
            self._ask_next_warmup()
        else:
            self._render_step(info["step"])

    def _ask_next_warmup(self):
        if self.warmup:
            key, item = self.warmup[0]
            self._say("Pip 🐣", "Warm-up: " + item["q"] +
                      "\n(Answer in your own words, then press Send. "
                      "You check yourself here, no marks!)")
            self.mode = ("warmup", key, item)
        else:
            self._say("Pip 🐣", "Warm-up done! 🎉 On with the quest.")
            self._render_step(self.session.curriculum.current_step())

    def _render_step(self, step):
        self._refresh_sidebar()
        if step is None:
            self._start_session({"quest": None, "warmup": [], "step": None})
            return
        kind = step["kind"]
        self.mode = ("step", kind)
        self._say("Pip 🐣", step["text"])
        if step.get("code"):
            self._say(None, step["code"], "code")
        if step.get("after"):
            self._say(None, step["after"])

        labels = {"show": "Continue ➜", "predict": "Type your guess below!",
                  "try": step.get("confirm", "Done!"),
                  "chat": "Continue ➜", "gate": "🏅 Check my program!",
                  "badge": "Continue ➜"}
        self.action_btn.configure(text=labels.get(kind, "Continue ➜"),
                                  state="normal" if kind != "predict"
                                  else "disabled")

    def _refresh_sidebar(self):
        quest = self.session.curriculum.current_quest()
        badges = self.session.curriculum.state["badges"]
        self.quest_label.configure(
            text=(quest["title"] if quest else "Course complete!"))
        self.badge_label.configure(
            text="🏅 " + "\n🏅 ".join(badges) if badges else "No badges yet "
            "— your first one is close!")

    # ------------------------------------------------------------- actions --

    def _action(self):
        mode = self.mode
        if mode[0] != "step":
            return
        kind = mode[1]
        if kind == "gate":
            self._gate_dialog()
        else:
            step = self.session.advance_step()
            self._render_step(step)

    def _send(self):
        text = self.entry.get().strip()
        if not text:
            return
        self.entry.delete(0, "end")
        self._say("You 🧒", text, "child")

        if self.mode[0] == "warmup":
            key, item = self.mode[1], self.mode[2]
            self._say("Pip 🐣", "Here's the answer card:\n\n" + item["a"] +
                      "\n\nDid you get it? Be honest, honesty is how the "
                      "warm-up learns what to ask you!")
            self._self_grade(key)
            return

        if self.mode[0] == "step" and self.mode[1] == "predict":
            step = self.session.curriculum.current_step()
            self._say("Pip 🐣", step["reveal"])
            self.action_btn.configure(text="Continue ➜", state="normal")
            self.mode = ("step", "show")
            # Live reaction to HER guess (arrives after the reveal; the
            # lesson never waits on the model).
            self._react_async(
                "The child just answered a prediction question and has now "
                "seen the correct answer. React in ONE or TWO short "
                "sentences to HER SPECIFIC guess: if she was right, "
                "congratulate her enthusiastically and name what she got "
                "right; if partly right, celebrate the close part; if "
                "wrong, warmly praise the attempt and the thinking. Do NOT "
                "repeat the lesson explanation — she just read it.",
                "PREDICTION QUESTION:\n" + step["text"] +
                ("\nCODE:\n" + step["code"] if step.get("code") else "") +
                "\nCORRECT ANSWER SHE HAS NOW SEEN:\n" + step["reveal"] +
                "\nHER GUESS WAS: " + text)
            return

        # Free chat through the safety pipeline, off the UI thread.
        self.action_btn.configure(state="disabled")
        self._say("Pip 🐣", "…thinking… 🤔")
        threading.Thread(target=self._chat_worker, args=(text,),
                         daemon=True).start()

    def _chat_worker(self, text):
        reply = self.session.child_message(text)
        self.root.after(0, self._chat_done, reply)

    def _chat_done(self, reply):
        # Remove the "thinking" placeholder line.
        self.chat.configure(state="normal")
        self.chat.delete("end-4l", "end-1c")
        self.chat.insert("end", "\n")
        self.chat.configure(state="disabled")
        self._say("Pip 🐣", reply)
        self.action_btn.configure(state="normal")

    def _self_grade(self, key):
        win = tk.Toplevel(self.root)
        win.title("Did you get it?")
        win.configure(bg=COLORS["bg"])
        tk.Label(win, text="Did you get it right?", bg=COLORS["bg"],
                 font=("Segoe UI", 12)).pack(padx=20, pady=(16, 8))
        row = tk.Frame(win, bg=COLORS["bg"])
        row.pack(pady=(0, 16))

        def grade(correct):
            self.session.curriculum.record_deck_answer(key, correct)
            self.warmup.pop(0)
            win.destroy()
            self._ask_next_warmup()

        tk.Button(row, text="Yes! ✅", font=("Segoe UI", 11), padx=14,
                  command=lambda: grade(True)).pack(side="left", padx=8)
        tk.Button(row, text="Not quite 🌱", font=("Segoe UI", 11), padx=14,
                  command=lambda: grade(False)).pack(side="left", padx=8)

    def _pick_workspace_file(self):
        path = filedialog.askopenfilename(
            initialdir=self.workspace, title="Pick your program",
            filetypes=[("Python programs", "*.py")])
        if not path:
            return None, None
        if os.path.commonpath([os.path.abspath(path), self.workspace]) != \
                os.path.abspath(self.workspace):
            messagebox.showinfo(
                "Just your Coding folder!",
                "Pip can only look at programs inside your Coding folder "
                "on the Desktop. That's one of the workshop safety rules!")
            return None, None
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read(), os.path.basename(path)

    def _gate_dialog(self):
        source, name = self._pick_workspace_file()
        if source is None:
            return
        passed, kid_message = self.session.submit_gate(source)
        if passed:
            # Personal congratulation on her actual code, live.
            self._react_async(
                "The child just PASSED a badge challenge with the program "
                "below. Congratulate her in ONE to THREE sentences and "
                "refer to something SPECIFIC and nice in her code (a "
                "variable name she chose, a message she wrote, a clever "
                "bit). Be genuinely delighted, not generic.",
                "HER PROGRAM (" + (name or "her file") + "):\n" + source)
            step = self.session.advance_step()
            self._render_step(step)
        else:
            self._say("Pip 🐣", kid_message)

    def _react_async(self, instruction, content):
        """Fire a live model reaction; it appears when ready and is skipped
        silently if the model is down."""
        def worker():
            reply = self.session.model_react(instruction, content)
            if reply:
                self.root.after(0, lambda: self._say("Pip 🐣", reply))
        threading.Thread(target=worker, daemon=True).start()

    def _check_code_dialog(self):
        source, name = self._pick_workspace_file()
        if source is None:
            return
        verdict, message = self.session.check_her_code(source, name)
        self._say("Pip 🐣", message)

    def _open_shop(self):
        if self.shop is None:
            self._say("Pip 🐣", "The Package Shop isn't set up on this "
                      "computer yet — ask a grown-up to run the installer's "
                      "shop step. No rush, we have plenty to build!")
            return
        badges = self.session.curriculum.state["badges"]
        items = self.shop.available(badges)
        if not items:
            self._say("Pip 🐣", "The shop unlocks when you earn the Puzzle "
                      "Solver badge — not far off! Keep questing. 🧩")
            return
        win = tk.Toplevel(self.root)
        win.title("🛍️ The Package Shop")
        win.configure(bg=COLORS["bg"])
        tk.Label(win, text="Everything on this shelf is checked and safe.",
                 bg=COLORS["bg"], font=("Segoe UI", 11, "italic")).pack(
            padx=16, pady=(12, 6))
        for item in items:
            row = tk.Frame(win, bg="white", relief="groove", bd=1)
            row.pack(fill="x", padx=16, pady=4)
            tk.Label(row, text="%s %s — %s" % (item["emoji"], item["name"],
                                               item["blurb"]),
                     bg="white", font=("Segoe UI", 11), wraplength=380,
                     justify="left").pack(side="left", padx=10, pady=8)
            tk.Button(row, text="Install",
                      command=lambda i=item, w=win: self._install_pkg(i, w),
                      bg=COLORS["button"], fg="white",
                      font=("Segoe UI", 10, "bold")).pack(
                side="right", padx=10)

    def _install_pkg(self, item, win):
        win.destroy()
        self._say("Pip 🐣", "Installing %s from the shelf… 📦" % item["name"])
        def worker():
            ok, message = self.shop.install(item)
            self.root.after(0, lambda: self._say("Pip 🐣", message))
        threading.Thread(target=worker, daemon=True).start()

    def _on_close(self):
        self.session.end()
        self.root.destroy()


def main():
    try:
        root = tk.Tk()
        TutorApp(root)
        root.mainloop()
    except Exception:
        # Windowed exe has no console; leave a note a grown-up can find/send.
        import traceback
        with open(os.path.join(APP_DIR, "crash.log"), "a",
                  encoding="utf-8") as f:
            f.write(traceback.format_exc() + "\n")
        raise


if __name__ == "__main__":
    main()
