"""Live check of the model_react slot: does it actually respond to what the
child typed, congratulating a right guess and encouraging a wrong one?"""

import json
import os
import sys
import tempfile

APP = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, APP)

from engine.session import TutorSession  # noqa: E402

cfg = json.load(open(os.path.join(APP, "config.json"), encoding="utf-8"))
tmp = tempfile.mkdtemp()
s = TutorSession(cfg, os.path.join(APP, "lessons"),
                 os.path.join(tmp, "progress.json"), tmp)

instruction = ("The child just answered a prediction question and has now "
               "seen the correct answer. React in ONE or TWO short "
               "sentences to HER SPECIFIC guess: if she was right, "
               "congratulate her enthusiastically and name what she got "
               "right; if partly right, celebrate the close part; if wrong, "
               "warmly praise the attempt and the thinking. Do NOT repeat "
               "the lesson explanation - she just read it.")
question = ("PREDICTION QUESTION:\nWhat does this print?\nCODE:\n"
            "score = 0\nscore = 10\nprint(score)\n"
            "CORRECT ANSWER SHE HAS NOW SEEN:\nIt prints: 10 - a box holds "
            "one thing at a time, the newest value replaces the old one.\n"
            "HER GUESS WAS: ")

for guess, label in [("i think it prints 10 because the 0 gets replaced", "RIGHT"),
                     ("it prints 0 and then 10?", "PARTLY"),
                     ("umm 010?", "WRONG")]:
    reply = s.model_react(instruction, question + guess)
    assert reply, "model unavailable"
    print("[%s guess] %s" % (label, reply.strip().replace(chr(10), " ")[:220]))
    print()
print("REACT LIVE: OK")
