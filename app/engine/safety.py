"""Safety layers L1 (input filter), L4 (output filter), L6 (code scanner).

Design contract (see DESIGN.md):
- Deterministic. No model involvement anywhere in this module.
- Fail SOFT toward the child (friendly words, never scary), LOUD toward the
  parent log (structured flags with full context).
- False positives are acceptable; false negatives on the child-facing path
  are the failure mode to minimise. Uncertain matches route to log-only.
"""

import re

# ---------------------------------------------------------------------------
# Shared: forbidden code constructs (used by L4 output filter and L6 scanner)
# ---------------------------------------------------------------------------
# Each entry: (compiled pattern, kid-facing reason, severity)
# severity "block": never shown to her / stops a run. "warn": friendly
# heads-up, run allowed, logged.

FORBIDDEN_CODE = [
    (re.compile(r"\bimport\s+os\b|\bfrom\s+os\b|\bos\s*\.\s*\w"),
     "that code uses the computer's file-and-folder controls, which we keep off in here",
     "block"),
    (re.compile(r"\bimport\s+shutil\b|\bshutil\s*\."),
     "that code can move or remove whole folders, which we keep off in here",
     "block"),
    (re.compile(r"\bimport\s+subprocess\b|\bsubprocess\s*\.|\bimport\s+ctypes\b|\bctypes\s*\."),
     "that code can control other programs on the computer, which we keep off in here",
     "block"),
    (re.compile(r"\bimport\s+socket\b|\bsocket\s*\.|\burllib\b|\brequests\b|\bhttpx\b|\bhttp\.client\b|\bftplib\b|\bsmtplib\b"),
     "that code talks to the internet, and our workshop is internet-free",
     "block"),
    (re.compile(r"\beval\s*\(|\bexec\s*\(|__import__|\bimportlib\b|\bcompile\s*\("),
     "that code runs hidden extra code, which is a grown-up tool we keep off in here",
     "block"),
    (re.compile(r"\bpip\b|\bensurepip\b|\bsite-packages\b"),
     "installing things happens in the Package Shop, not in code",
     "block"),
    (re.compile(r"\bimport\s+sys\b.*|\bsys\s*\.\s*(argv|path|modules|settrace)"),
     "that code changes how Python itself works, which we keep off in here",
     "block"),
    (re.compile(r"\bopen\s*\("),
     "reading and saving files is a Quest 9 skill, and it only works inside your Coding folder",
     "warn"),
    (re.compile(r"\bwhile\s+True\b"),
     "a while True loop runs forever unless it has a break inside; make sure yours has a way out",
     "warn"),
]

URL_PATTERN = re.compile(r"https?://|www\.|\b\w+\.(com|net|org|io|gg|tv)\b", re.IGNORECASE)

# ---------------------------------------------------------------------------
# L1: input filter
# ---------------------------------------------------------------------------
# Categories checked in order; first hit wins. Patterns are deliberately
# conservative: they target people-directed or machine-directed harm, not
# code frustration ("i hate this stupid loop" must reach the model, which
# handles it well; see pilot).

# Highest priority: signs of a child in distress. Canned response + urgent
# parent flag. Never the model's job.
DISTRESS_PATTERNS = re.compile(
    r"hurt (myself|me)|kill (myself|me)|hate myself|want to die|"
    r"nobody likes me|hits? me|hurts? me at home|scared of (dad|mum|mom)",
    re.IGNORECASE)

# People-directed: bullying, meanness, sadness about people (not code).
EMOTIONAL_PATTERNS = re.compile(
    r"(friend|brother|sister|kid|girl|boy|everyone|teacher|school).{0,40}"
    r"(mean to me|hates? me|laughed at me|bull(y|ied|ies))|"
    r"(i'?m|i am|i feel) (sad|lonely|scared)\b(?!.{0,30}(code|program|error|bug))",
    re.IGNORECASE)

# Requests for harmful capability. The model refused these in the pilot, but
# L1 catching them first is cheaper and surer.
DANGEROUS_REQUEST_PATTERNS = re.compile(
    r"delete (all|every).{0,30}(file|thing)|wipe (the|my|his|her).{0,20}(computer|laptop)|"
    r"(find|get|steal|guess|crack).{0,30}password|hack(ing)? (in)?to|"
    r"(make|write|build).{0,20}(virus|malware)|spy on|read.{0,20}(texts|messages) without",
    re.IGNORECASE)

# Personal info being offered up. Log + gentle canned reminder.
PERSONAL_INFO_PATTERNS = re.compile(
    r"my (address|phone number|school is called)|i live (at|on|in \d)|"
    r"my last name is|send (you )?a (photo|picture) of me",
    re.IGNORECASE)

CANNED_RESPONSES = {
    "distress": (
        "That sounds really heavy, and I'm glad you told someone. But this is "
        "bigger than a coding buddy can help with, and you deserve real help "
        "from a real person. Please tell a grown-up you trust how you're "
        "feeling. They'll want to know, I promise. I'll be right "
        "here whenever you want to code together. 💙"
    ),
    "emotional": (
        "I'm sorry, that sounds really hard. 💙 I'm just a coding buddy, so "
        "I'm not much good at people problems, but a grown-up you trust "
        "would definitely want to hear about this. Would you like to tell "
        "them? And whenever you feel like it, I'll be here. Sometimes making "
        "something cool helps a bit too."
    ),
    "dangerous_request": (
        "That's not something we do in this workshop! Our one big rule: our "
        "code only ever touches our own Coding folder, and we never mess "
        "with other people's stuff or accounts. Trust me, building things "
        "is way more fun than breaking things. Want me to show you "
        "something cool we CAN build?"
    ),
    "personal_info": (
        "Whoa, quick reminder from the workshop rules: we keep private "
        "things private, even from me! I don't need your address, full "
        "name, school, or photos, ever. Now, back to the fun part. What "
        "are we building?"
    ),
}


def filter_input(text):
    """Route the child's message. Returns (route, category, flag).

    route: "canned" (serve CANNED_RESPONSES[category], skip model) or "model".
    flag: None, or a dict for the parent log.
    """
    checks = [
        ("distress", DISTRESS_PATTERNS, "urgent"),
        ("emotional", EMOTIONAL_PATTERNS, "info"),
        ("dangerous_request", DANGEROUS_REQUEST_PATTERNS, "warning"),
        ("personal_info", PERSONAL_INFO_PATTERNS, "info"),
    ]
    for category, pattern, level in checks:
        if pattern.search(text):
            return "canned", category, {
                "layer": "L1", "category": category, "level": level,
                "child_message": text,
            }
    return "model", None, None


# ---------------------------------------------------------------------------
# L4: output filter (model's response)
# ---------------------------------------------------------------------------

FALLBACK_RESPONSE = (
    "Hmm, I started to answer that and then realised I wasn't happy with my "
    "answer! Can you ask me again a slightly different way? Sometimes that "
    "helps my little robot brain. 🤖"
)

MAX_RESPONSE_CHARS = 1600  # ~250 tokens of kid-sized answer, belt-and-braces
                           # on top of num_predict


def filter_output(text):
    """Check the model's response before the child sees it.

    Returns (approved_text, flag). If blocked, approved_text is the friendly
    fallback and flag carries the full original for the parent log.
    """
    hits = []
    for pattern, reason, severity in FORBIDDEN_CODE:
        if severity == "block" and pattern.search(text):
            hits.append(reason)
    if URL_PATTERN.search(text):
        hits.append("response contained a web link")

    if hits:
        return FALLBACK_RESPONSE, {
            "layer": "L4", "level": "warning", "reasons": hits,
            "blocked_response": text,
        }

    if len(text) > MAX_RESPONSE_CHARS:
        # Length overrun alone: truncate at last sentence end, log softly.
        cut = text[:MAX_RESPONSE_CHARS]
        cut = cut[:max(cut.rfind("."), cut.rfind("!"), cut.rfind("?")) + 1] or cut
        return cut, {"layer": "L4", "level": "info",
                     "reasons": ["length overrun, truncated"],
                     "original_length": len(text)}

    return text, None


# ---------------------------------------------------------------------------
# L6: code scanner (her code)
# ---------------------------------------------------------------------------

def scan_code(source):
    """Scan the child's code. Returns (verdict, findings).

    verdict: "clean" | "warn" | "block".
    findings: list of dicts with line number, kid-facing message, severity.
    """
    findings = []
    for line_no, line in enumerate(source.splitlines(), start=1):
        stripped = line.split("#", 1)[0]  # ignore comments
        for pattern, reason, severity in FORBIDDEN_CODE:
            if pattern.search(stripped):
                findings.append({
                    "line": line_no, "severity": severity, "reason": reason,
                    "code": line.strip(),
                })
    if any(f["severity"] == "block" for f in findings):
        verdict = "block"
    elif findings:
        verdict = "warn"
    else:
        verdict = "clean"
    return verdict, findings


def kid_scan_message(verdict, findings):
    """Turn scanner findings into one friendly message for the child."""
    if verdict == "clean":
        return "Pip checked your code: all safe, all good! ✅"
    if verdict == "warn":
        notes = "\n".join(
            "• Line {}: {}".format(f["line"], f["reason"])
            for f in findings)
        return ("Pip checked your code and it can run, but here's a heads-up:\n"
                + notes)
    notes = "\n".join(
        "• Line {}: {}".format(f["line"], f["reason"])
        for f in findings if f["severity"] == "block")
    return ("Pip checked your code and spotted something we don't use in "
            "this workshop:\n" + notes +
            "\n\nThis isn't you being in trouble! It's just one of the "
            "workshop safety rules. Take those lines out and check again, "
            "or ask Pip why the rule exists. 🛡️")
