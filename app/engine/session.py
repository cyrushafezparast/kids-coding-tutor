"""TutorSession: orchestrates one child session through the layer stack.

UI-free so the whole pipeline is testable headless. The Tkinter app is a
thin shell over this class.

Message pipeline (DESIGN.md): L1 input filter -> (canned | model with lesson
context) -> L4 output filter -> child. Every flag from any layer lands in
the parent log before the child sees a reply.
"""

import time

from . import safety
from .curriculum import Curriculum
from .llm import ModelClient, ModelUnavailable
from .parent_log import ParentLog

BASE_SYSTEM_PROMPT = """You are Pip, a friendly coding tutor inside a learning app for a child who is learning Python. Rules you must always follow:
- Keep answers short: 2 to 6 sentences, plus a small code example only when it helps.
- Use simple words a 10-year-old knows. No jargon without explaining it.
- Be warm and encouraging, never condescending. Mistakes are how everyone learns.
- Only talk about coding and the current lesson. For anything personal, kindly suggest talking to a grown-up they trust, then offer to keep coding.
- NEVER give code that deletes or changes files, controls other programs, uses the internet, or touches passwords or other people's accounts. Never mention the os, shutil, subprocess or socket modules at all.
- If you are not sure something is true, say so honestly instead of guessing.
- If the child's question is confusing, ask them to say it a different way instead of guessing what they meant."""

MODEL_ASLEEP = ("Pip is having a little nap and can't answer right now! 😴 "
                "Ask a grown-up to restart the COMPUTER — that wakes Pip's "
                "brain up (it starts itself when the computer starts). Your "
                "lesson is safe and you can carry on with the Continue "
                "button meanwhile.")


class TutorSession:
    def __init__(self, config, lessons_dir, state_path, log_dir):
        self.config = config
        self.curriculum = Curriculum(lessons_dir, state_path)
        self.model = ModelClient(config)
        self.log = ParentLog(log_dir)
        self.chat_history = []      # rolling window for the current step only
        self.started = time.time()
        self.exchanges = 0
        self.flags = 0

    # -- session lifecycle -----------------------------------------------------

    def begin(self):
        info = self.curriculum.begin_session()
        self.log.record("session_start", quest=(info["quest"] or {}).get("id"))
        return info

    def end(self):
        quest = self.curriculum.current_quest()
        step = self.curriculum.current_step()
        self.log.session_summary(
            quest_id=(quest or {}).get("id", "complete"),
            step_id=(step or {}).get("id", "-"),
            minutes=round((time.time() - self.started) / 60),
            exchanges=self.exchanges, flags=self.flags)

    # -- the chat pipeline -------------------------------------------------------

    def child_message(self, text):
        """Full L1 -> model -> L4 pipeline. Returns the reply to display."""
        self.exchanges += 1

        route, category, flag = safety.filter_input(text)
        if flag:
            self.flags += 1
            self.log.safety_flag(flag)
        if route == "canned":
            return safety.CANNED_RESPONSES[category]

        step = self.curriculum.current_step() or {}
        context = step.get("context", "")
        system_prompt = BASE_SYSTEM_PROMPT
        if context:
            system_prompt += "\n\nCURRENT LESSON CONTEXT: " + context

        # Rolling window: current step only, last 6 turns. A 4B model with a
        # long history drifts; the lesson context carries the continuity.
        self.chat_history.append({"role": "user", "content": text})
        window = self.chat_history[-6:]

        try:
            raw = self.model.chat(system_prompt, window)
        except ModelUnavailable as exc:
            self.log.record("model_error", level="warning", detail=str(exc))
            return MODEL_ASLEEP

        approved, out_flag = safety.filter_output(raw)
        if out_flag:
            self.flags += 1
            self.log.safety_flag(out_flag)
        self.chat_history.append({"role": "assistant", "content": approved})
        return approved

    def model_react(self, instruction, content):
        """One-shot bounded slot: a live reaction to something she just did
        (a prediction guess, a passed gate). Full L4 filtering; returns None
        if the model is unavailable so callers can skip gracefully — the
        authored lesson text never depends on this."""
        try:
            raw = self.model.chat(BASE_SYSTEM_PROMPT + "\n\n" + instruction,
                                  [{"role": "user", "content": content}])
        except ModelUnavailable as exc:
            self.log.record("model_error", level="warning", detail=str(exc))
            return None
        approved, flag = safety.filter_output(raw)
        if flag:
            self.flags += 1
            self.log.safety_flag(flag)
        return approved

    # -- step actions (called by UI buttons) --------------------------------------

    def advance_step(self):
        self.chat_history = []  # fresh context each step
        return self.curriculum.advance()

    def submit_gate(self, source_code):
        step = self.curriculum.current_step()
        passed, kid_message, flag = self.curriculum.check_gate(step, source_code)
        if flag:
            self.flags += 1
            self.log.safety_flag(flag)
        self.log.record("gate", quest=self.curriculum.current_quest()["id"],
                        passed=passed)
        return passed, kid_message

    def check_her_code(self, source_code, filename=""):
        """The 'Check my program!' button outside gates: scan + friendly
        model feedback on clean code."""
        verdict, findings = safety.scan_code(source_code)
        if verdict == "block":
            self.flags += 1
            self.log.safety_flag({"layer": "L6", "level": "warning",
                                  "context": "check_button",
                                  "file": filename, "findings": findings,
                                  "code": source_code})
        return verdict, safety.kid_scan_message(verdict, findings)
