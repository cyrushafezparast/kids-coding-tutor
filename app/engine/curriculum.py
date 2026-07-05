"""Curriculum engine: quest/step state machine + spaced-retrieval deck.

The scaffold, not the model, owns ALL of this. Gate checks are deterministic
(regex + scanner); the model never awards badges (DESIGN.md).
"""

import json
import os
import re
import time

from . import safety

DAY = 86400
# Expanding review intervals, kid-sized: next session, 3 days, 1 week, 1 month.
DECK_INTERVALS = (0, 3 * DAY, 7 * DAY, 30 * DAY)
WARMUP_SIZE = 3


class Curriculum:
    def __init__(self, lessons_dir, state_path):
        self.quests = []
        for name in sorted(os.listdir(lessons_dir)):
            if name.endswith(".json"):
                with open(os.path.join(lessons_dir, name), encoding="utf-8") as f:
                    self.quests.append(json.load(f))
        self.state_path = state_path
        self.state = self._load_state()

    def _load_state(self):
        if os.path.exists(self.state_path):
            with open(self.state_path, encoding="utf-8") as f:
                return json.load(f)
        return {"quest_index": 0, "step_index": 0, "badges": [],
                "deck": {}, "sessions": 0}

    def save(self):
        tmp = self.state_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.state, f, indent=1, ensure_ascii=False)
        os.replace(tmp, self.state_path)

    # -- position ------------------------------------------------------------

    def current_quest(self):
        i = self.state["quest_index"]
        return self.quests[i] if i < len(self.quests) else None

    def current_step(self):
        quest = self.current_quest()
        if quest is None:
            return None  # course complete: workshop mode
        return quest["steps"][self.state["step_index"]]

    def advance(self):
        quest = self.current_quest()
        self.state["step_index"] += 1
        if self.state["step_index"] >= len(quest["steps"]):
            self._complete_quest(quest)
        self.save()
        return self.current_step()

    def _complete_quest(self, quest):
        if quest["badge"]["name"] not in self.state["badges"]:
            self.state["badges"].append(quest["badge"]["name"])
        now = time.time()
        for item in quest.get("deck", []):
            self.state["deck"][item["id"]] = {
                "q": item["q"], "a": item["a"],
                "due": now, "interval_idx": 0, "streak": 0,
            }
        self.state["quest_index"] += 1
        self.state["step_index"] = 0

    # -- gates ----------------------------------------------------------------

    def check_gate(self, step, source_code):
        """Deterministic gate check. Returns (passed, kid_message, flag).

        The scanner runs FIRST: a gate submission that trips a block never
        passes regardless of the pattern check.
        """
        check = step["check"]
        verdict, findings = safety.scan_code(source_code)
        if check.get("must_pass_scanner", True) and verdict == "block":
            return False, safety.kid_scan_message(verdict, findings), {
                "layer": "L6", "level": "warning", "context": "gate",
                "findings": findings, "code": source_code}
        if check["type"] == "code_check":
            if re.search(check["must_contain_pattern"], source_code):
                return True, None, None
            return False, check["fail_soft_text"], None
        if check["type"] == "she_confirms":
            return True, None, None
        raise ValueError("unknown gate check type: " + check["type"])

    # -- spaced retrieval deck -------------------------------------------------

    def warmup_questions(self):
        """Up to WARMUP_SIZE due items, most overdue first."""
        now = time.time()
        due = [(item["due"], key, item)
               for key, item in self.state["deck"].items()
               if item["due"] <= now]
        due.sort()
        return [(key, item) for _, key, item in due[:WARMUP_SIZE]]

    def record_deck_answer(self, key, correct):
        item = self.state["deck"][key]
        if correct:
            item["streak"] += 1
            item["interval_idx"] = min(item["interval_idx"] + 1,
                                       len(DECK_INTERVALS) - 1)
        else:
            item["streak"] = 0
            item["interval_idx"] = 0
        item["due"] = time.time() + DECK_INTERVALS[item["interval_idx"]]
        self.save()

    # -- session bookkeeping ----------------------------------------------------

    def begin_session(self):
        self.state["sessions"] += 1
        self.save()
        return {"warmup": self.warmup_questions(),
                "quest": self.current_quest(),
                "step": self.current_step(),
                "badges": list(self.state["badges"])}
