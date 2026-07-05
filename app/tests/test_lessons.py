"""Validates every lesson file: schema, gate regexes, and — crucially —
that each gate PASSES a realistic correct kid solution (including messy
layouts) and FAILS a wrong one.
"""

import json
import os
import re
import sys

LESSONS = os.path.join(os.path.dirname(__file__), "..", "lessons")

STEP_KINDS = {"show", "predict", "try", "chat", "gate", "badge"}

# Realistic solutions a 10-year-old might actually produce, deliberately in
# awkward-but-correct layouts. Wrong ones are near-misses, not nonsense.
GATE_SAMPLES = {
    "quest01": {
        "right": ['print("knock knock")\nprint("who is there")\nprint("MOO")'],
        "wrong": ['print("only one line")'],
    },
    "quest02": {
        "right": ['score = 0\nscore = score + 10\nscore = score + 10\n'
                  'score = score + 10\nprint(score)'],
        "wrong": ['score = 0\nscore = score + 10\nprint(score)'],
    },
    "quest03": {
        "right": ['name = input("name? ")\nfood = input("food? ")\n'
                  'print("hi " + name + " eat " + food)'],
        "wrong": ['name = input("name? ")\nprint("hi " + name)'],
    },
    "quest04": {
        # THE key case: alternating question/check layout.
        "right": ['score = 0\n'
                  'a = input("2+2? ")\nif a == "4":\n    score = score + 10\n'
                  'b = input("cat sound? ")\nif b == "meow":\n    score = score + 10\n'
                  'c = input("best pip? ")\nif c == "pip":\n    score = score + 10\n'
                  'print(score)'],
        "wrong": ['score = 0\na = input("2+2? ")\nif a == "4":\n'
                  '    score = score + 10\nprint(score)'],
    },
    "quest05": {
        "right": ['secret = "7"\nguess = input("guess! ")\n'
                  'while guess != secret:\n    print("nope")\n'
                  '    guess = input("guess! ")\nprint("YOU WIN")'],
        "wrong": ['secret = "7"\nguess = input("guess! ")\n'
                  'if guess != secret:\n    print("nope")'],
    },
    "quest06": {
        "right": ['import turtle\nt = turtle.Turtle()\nt.pencolor("gold")\n'
                  'for p in range(5):\n    t.forward(150)\n    t.left(144)'],
        "wrong": ['import turtle\nt = turtle.Turtle()\nt.forward(100)\nt.left(90)'],
    },
    "quest07": {
        "right": ['import turtle\nt = turtle.Turtle()\n\n'
                  'def star(size):\n    for p in range(5):\n'
                  '        t.forward(size)\n        t.left(144)\n\n'
                  'star(50)\nstar(100)\nstar(150)'],
        # Loop uses range(4): range( must not count as "her function called".
        "wrong": ['import turtle\nt = turtle.Turtle()\n\n'
                  'def star(size):\n    for p in range(4):\n'
                  '        t.forward(size)\n        t.left(90)\n\nstar(50)'],
    },
    "quest08": {
        "right": ['import random\nwho = ["Grandma", "a ninja"]\n'
                  'did = ["ate", "karate-chopped"]\n'
                  'print(random.choice(who) + " " + random.choice(did) + " the moon")'],
        "wrong": ['import random\nwho = ["Grandma", "a ninja"]\n'
                  'print(random.choice(who))'],
    },
    "quest09": {
        "right": ['print("QUIZ SHOW")\nscore = 0\nqs = ["2+2?", "cat sound?"]\n'
                  'for q in qs:\n    a = input(q)\n    if a == "4":\n'
                  '        score = score + 10\nprint(score)'],
        "wrong": ['print("just a title, no game yet")'],
    },
    "quest10": {
        "right": ['scores = [23, 61, 8]\nbest = scores[0]\n'
                  'for s in scores:\n    if s > best:\n        best = s\nprint(best)'],
        "wrong": ['scores = [23, 61, 8]\nprint(max(scores))'],
    },
    "quest11": {
        "right": ['import pyfiglet\nimport cowsay\n'
                  'cowsay.trex(pyfiglet.figlet_format("HI"))'],
        "wrong": ['import pyfiglet\nprint(pyfiglet.figlet_format("HI"))'],
    },
    "quest12": {
        "right": ['import pgzrun\nWIDTH = 500\nHEIGHT = 400\nscore = 0\nball_y = 0\n'
                  'def draw():\n    screen.fill("darkblue")\n'
                  '    screen.draw.text(str(score), center=(50, 20), fontsize=40)\n'
                  'def update():\n    global ball_y\n    ball_y = ball_y + 3\n'
                  'pgzrun.go()'],
        "wrong": ['import pgzrun\nWIDTH = 500\ndef draw():\n    screen.fill("blue")\n'
                  'pgzrun.go()'],
    },
    "quest13": {
        "right": ['from guizero import App, Text, PushButton, TextBox\n'
                  'def greet():\n    out.value = "Hello " + box.value\n'
                  'app = App(title="hi")\nbox = TextBox(app)\n'
                  'b = PushButton(app, text="go", command=greet)\n'
                  'out = Text(app, text="...")\napp.display()'],
        "wrong": ['from guizero import App, Text\napp = App(title="hi")\n'
                  'Text(app, text="static")\napp.display()'],
    },
    "quest14": {
        "right": ['import pgzrun\nWIDTH = 500\nHEIGHT = 400\nmode = "menu"\nscore = 0\n'
                  'def draw():\n    if mode == "menu":\n        screen.draw.text("MY GAME", center=(250,200))\n'
                  'def update():\n    global mode\n    if keyboard.space:\n        mode = "playing"\n'
                  'pgzrun.go()'],
        "wrong": ['print("not a game or app at all")'],
    },
}

failures = []


def check(name, cond, detail=""):
    if cond:
        print("  ok  " + name)
    else:
        failures.append(name)
        print("FAIL  " + name + ("  <- " + detail if detail else ""))


for fname in sorted(os.listdir(LESSONS)):
    if not fname.endswith(".json"):
        continue
    with open(os.path.join(LESSONS, fname), encoding="utf-8") as f:
        quest = json.load(f)
    qid = quest["id"]
    print(qid)

    check(qid + ": required fields",
          all(k in quest for k in ("id", "title", "badge", "steps", "deck")))
    check(qid + ": step kinds valid",
          all(s["kind"] in STEP_KINDS for s in quest["steps"]))
    check(qid + ": chat steps carry context",
          all(s.get("context") for s in quest["steps"] if s["kind"] == "chat"))
    check(qid + ": ends with badge award",
          quest["steps"][-1]["kind"] == "badge")

    gates = [s for s in quest["steps"] if s["kind"] == "gate"]
    check(qid + ": exactly one gate", len(gates) == 1)
    gate = gates[0]

    if gate["check"]["type"] == "code_check":
        pattern = re.compile(gate["check"]["must_contain_pattern"])
        check(qid + ": gate has fail_soft_text",
              bool(gate["check"].get("fail_soft_text")))
        samples = GATE_SAMPLES.get(qid)
        check(qid + ": gate samples exist in this test", samples is not None)
        if samples:
            for i, code in enumerate(samples["right"]):
                check(qid + ": correct solution %d passes" % i,
                      bool(pattern.search(code)))
            for i, code in enumerate(samples["wrong"]):
                check(qid + ": near-miss %d fails" % i,
                      not pattern.search(code))

print()
if failures:
    print("%d FAILURES: %s" % (len(failures), ", ".join(failures)))
    sys.exit(1)
print("all lesson checks passed")
