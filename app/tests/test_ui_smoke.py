"""Headless UI smoke test: instantiate the app, walk several step kinds."""

import os
import shutil
import sys

APP = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, APP)
sys.argv = [os.path.join(APP, "tutor.py")]

# Fresh state: this test drives the real app, which persists progress in
# app/data. Stale state from a previous run changes the step walk.
shutil.rmtree(os.path.join(APP, "data"), ignore_errors=True)

import tkinter as tk  # noqa: E402
import tutor  # noqa: E402

root = tk.Tk()
root.withdraw()
app = tutor.TutorApp(root)

app._action()                       # welcome -> open-thonny
app._action()                       # -> first-print
app._action()                       # -> predict-1 (send-your-guess mode)
assert str(app.action_btn["state"]) == "disabled"

app.entry.insert(0, "it says hello world")
app._send()                         # predict answered -> reveal shown
assert str(app.action_btn["state"]) == "normal"

chat_text = app.chat.get("1.0", "end")
assert "Hello, world!" in chat_text and "quotes" in chat_text

app._on_close()
shutil.rmtree(os.path.join(APP, "data"), ignore_errors=True)
print("UI smoke test: OK")
