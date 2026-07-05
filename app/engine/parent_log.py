"""L7: the parent log. Append-only JSONL plus a human-readable summary.

Everything any safety layer flags lands here, with full context. The log's
location is documented in the parent guide, not hidden; the child is told
the log exists (honesty is part of the safety design, and 'the tutor keeps
notes for your grown-ups' is itself a gentle guardrail).
"""

import json
import os
import time

LEVELS = ("info", "warning", "urgent")


class ParentLog:
    def __init__(self, log_dir):
        self.log_dir = log_dir
        os.makedirs(log_dir, exist_ok=True)
        self.jsonl_path = os.path.join(log_dir, "tutor-log.jsonl")

    def record(self, event_type, level="info", **details):
        assert level in LEVELS
        entry = {
            "time": time.strftime("%Y-%m-%d %H:%M:%S"),
            "type": event_type,   # safety_flag | session | gate | package | model_error
            "level": level,
            **details,
        }
        with open(self.jsonl_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return entry

    # -- convenience wrappers used by the engine ---------------------------

    def safety_flag(self, flag):
        return self.record("safety_flag", level=flag.get("level", "warning"),
                           **{k: v for k, v in flag.items() if k != "level"})

    def session_summary(self, quest_id, step_id, minutes, exchanges, flags):
        return self.record("session", quest=quest_id, reached_step=step_id,
                           minutes=minutes, chat_exchanges=exchanges,
                           flags_this_session=flags)

    def render_summary(self):
        """Human-readable digest, newest first: urgent items on top."""
        if not os.path.exists(self.jsonl_path):
            return "No sessions yet."
        entries = []
        with open(self.jsonl_path, encoding="utf-8") as f:
            for line in f:
                try:
                    entries.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
        urgent = [e for e in entries if e["level"] == "urgent"]
        out = []
        if urgent:
            out.append("=== NEEDS YOUR ATTENTION ===")
            for e in urgent:
                out.append("{time}  {type}: {detail}".format(
                    time=e["time"], type=e["type"],
                    detail=e.get("child_message", e.get("category", ""))))
            out.append("")
        out.append("=== RECENT ACTIVITY (newest first) ===")
        for e in reversed(entries[-30:]):
            out.append("{time}  [{level}] {type} {extra}".format(
                time=e["time"], level=e["level"], type=e["type"],
                extra=e.get("quest", e.get("category", ""))))
        return "\n".join(out)
