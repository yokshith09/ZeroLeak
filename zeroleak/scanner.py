"""Stage 1: deterministic pre-scanner (regex + checksums + dummy filter). Immune to prompt injection."""
import math
import re
from collections import Counter

from .taxonomy import Span

# --- checksums -------------------------------------------------------------
_VD = [[0,1,2,3,4,5,6,7,8,9],[1,2,3,4,0,6,7,8,9,5],[2,3,4,0,1,7,8,9,5,6],[3,4,0,1,2,8,9,5,6,7],
       [4,0,1,2,3,9,5,6,7,8],[5,9,8,7,6,0,4,3,2,1],[6,5,9,8,7,1,0,4,3,2],[7,6,5,9,8,2,1,0,4,3],
       [8,7,6,5,9,3,2,1,0,4],[9,8,7,6,5,4,3,2,1,0]]
_VP = [[0,1,2,3,4,5,6,7,8,9],[1,5,7,6,2,8,3,0,9,4],[5,8,0,3,7,9,6,1,4,2],[8,9,1,6,0,4,3,5,2,7],
       [9,4,5,3,1,2,6,8,7,0],[4,2,8,6,5,7,3,9,0,1],[2,7,9,3,8,0,6,4,1,5],[7,0,4,6,9,1,3,2,5,8]]
_VINV = [0,4,3,2,1,5,6,7,8,9]


def verhoeff_ok(digits: str) -> bool:
    c = 0
    for i, d in enumerate(reversed(digits)):
        c = _VD[c][_VP[i % 8][int(d)]]
    return c == 0


def verhoeff_digit(digits: str) -> str:
    """Check digit to append (used by tests/data generators to make valid synthetic Aadhaar)."""
    c = 0
    for i, d in enumerate(reversed(digits)):
        c = _VD[c][_VP[(i + 1) % 8][int(d)]]
    return str(_VINV[c])


def luhn_ok(digits: str) -> bool:
    total = 0
    for i, d in enumerate(reversed(digits)):
        n = int(d) * (2 if i % 2 else 1)
        total += n - 9 if n > 9 else n
    return total % 10 == 0


def entropy(s: str) -> float:
    if not s:
        return 0.0
    n = len(s)
    return -sum(c / n * math.log2(c / n) for c in Counter(s).values())


# --- dummy filter ------------------------------------------------------------
_DUMMY_MARKERS = ("example", "your_", "your-", "yourkey", "xxx", "***", "placeholder", "dummy", "sample",
                  "changeme", "change_me", "redacted", "<", ">", "${", "{{", "process.env", "os.environ",
                  "getenv", "todo", "fake", "insert_", "replace_me", "foobar")
_DUMMY_WORDS = {"true", "false", "null", "none", "required", "optional", "string", "password", "secret",
                "token", "na", "n/a", "empty", "default"}
_DUMMY_EMAIL_DOMAINS = re.compile(r"@(?:example\.(?:com|org|net)|test\.com|domain\.com|localhost)$", re.I)


def is_dummy(value: str) -> bool:
    v = value.strip("\"'` ").lower()
    if not v or v in _DUMMY_WORDS or len(set(v)) == 1:
        return True
    digits = re.sub(r"[\s-]", "", v)
    if digits.isdigit() and len(digits) >= 8 and len(set(digits)) <= 2:
        return True  # sandbox numbers: 4242 4242 4242 4242, 4111 1111 1111 1111, 5555 5555 5555 4444
    return any(m in v for m in _DUMMY_MARKERS)


# --- patterns ------------------------------------------------------------------
_UPI_HANDLES = ("okaxis|oksbi|okhdfcbank|okicici|ybl|ibl|axl|paytm|upi|apl|yapl|ptyes|ptaxis|pthdfc|ptsbi|"
                "axisbank|icici|sbi|hdfcbank|kotak|idfcbank|freecharge|jio|waaxis|wahdfcbank|wasbi|waicici|"
                "airtel|fbl|rbl|yesbank|indus|pnb|barodampay|aubank")
_SIMPLE = [  # (type, compiled regex); whole match is the span
    ("API_SECRET", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----")),
    ("API_SECRET", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("API_SECRET", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b|\bgithub_pat_[A-Za-z0-9_]{22,}")),
    ("API_SECRET", re.compile(r"\b(?:sk|rk)_live_[0-9A-Za-z]{16,}")),
    ("API_SECRET", re.compile(r"\bwhsec_[0-9A-Za-z]{16,}")),                          # Stripe/webhook signing secret
    ("API_SECRET", re.compile(r"\bsk-(?:proj-|ant-)?[A-Za-z0-9_-]{20,}")),
    ("API_SECRET", re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{10,}")),
    ("API_SECRET", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}")),
    ("API_SECRET", re.compile(r"\beyJ[A-Za-z0-9_-]{5,}\.eyJ[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]{5,}")),
    ("GOV_ID", re.compile(r"\b\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]\b")),          # GSTIN
    ("GOV_ID", re.compile(r"\b[A-Z]{3}[PCHFATBLJG][A-Z]\d{4}[A-Z]\b")),                # PAN
    ("FINANCIAL_ID", re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b")),                         # IFSC
    ("FINANCIAL_ID", re.compile(rf"\b[A-Za-z0-9._-]{{2,}}@(?:{_UPI_HANDLES})\b(?![.\w@])", re.I)),  # UPI
    ("PHONE", re.compile(r"(?<![\w+])(?:\+91[\s-]?|0)?[6-9]\d{4}[\s-]?\d{5}(?!\d)")),
    ("INTERNAL_NET", re.compile(r"(?<![\d.])(?:10(?:\.\d{1,3}){3}|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2}"
                                r"|192\.168(?:\.\d{1,3}){2})(?!\.?\d)")),
    # hostnames under private-use suffixes (RFC 6762 .local, RFC 8375 .home.arpa, ICANN-reserved .internal)
    ("INTERNAL_NET", re.compile(r"\b(?:[a-z0-9-]+\.)+(?:internal|local|lan|corp|intranet|home\.arpa)\b(?![\w-]|\.\w)", re.I)),
]
_EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_SK_TEST = re.compile(r"\bsk_test_([0-9A-Za-z]{8,})")
# not part of a longer digit-group run (e.g. the last 12 digits of a spaced 16-digit card)
_AADHAAR = re.compile(r"(?<![\w])(?<!\d[ -])[2-9]\d{3}[ -]?\d{4}[ -]?\d{4}(?![\w])(?![ -]\d)")
_AADHAAR_CTX = re.compile(r"aadhaa?r|aadhar|uidai|\buid\b", re.I)
_CARD = re.compile(r"(?<![\d])\d(?:[ -]?\d){12,18}(?![\d])")
_CURL_USER_PW = re.compile(r"(?:\s-u|--user)[ =]['\"]?[^\s:'\"]+:([^\s'\"]+)")  # curl -u user:pass
# password may itself contain '@' (e.g. "RedisP@ss2026"); greedy backtracking finds the rightmost
# '@' that is followed by a host (word chars, optional :port, then '/', end, or whitespace)
_DB_URI_PW = re.compile(r"\b[a-z][a-z0-9+.-]*://[^\s:/@]+:([^\s/]+)@(?=[\w.-]+(?::\d+)?(?:/|\s|$))", re.I)
# key may have a prefix: DB_PASSWORD, MYSQL_ROOT_PASSWORD, GH_TOKEN, AWS_SECRET_ACCESS_KEY
# chat-export speaker: "[7:02 PM] Nandini Hegde:", "12/03/24, 19:02 - Ravi K:", "[12.03.24 19:02] Ravi:"
_NAME = r"([A-Z][a-z][\w'.-]*(?:[ \t][A-Z][\w'.-]*){0,3})"
_CHAT_SPEAKER = re.compile(  # needs "[..time..]" or "date, time -": agenda lines like "9:30 Standup:" never match
    r"(?m)^[ \t]*(?:\[[^\]\n]{0,30}\d{1,2}:\d{2}[^\]\n]{0,12}\][ \t]*" + _NAME + r"[ \t]*(?::|$)"
    r"|\d{1,4}[/.-]\d{1,2}[/.-]\d{2,4},?[ \t]*\d{1,2}:\d{2}(?::\d{2})?[ \t]*(?:[AaPp]\.?[Mm]\.?)?[ \t]+-[ \t]*"
    + _NAME + r"[ \t]*:"
    r"|" + _NAME + r"[ \t]{1,3}\d{1,2}:\d{2}[ \t]*[AaPp][Mm][ \t]*$)")  # Slack/Teams copy: "Ravi Kumar  11:20 AM"
# PAN typed with spaces/hyphens ("WCPCG 4956 J", "J W X C J 1 9 4 0 C"); only next to the word PAN
_PAN_SPACED = re.compile(r"\b[A-Z](?:[ -]?[A-Z]){2}[ -]?[PCHFATBLJG][ -]?[A-Z](?:[ -]?\d){4}[ -]?[A-Z]\b")
_PAN_CTX = re.compile(r"\bp[ .-]?a[ .-]?n\b", re.I)
_NOT_SPEAKERS = {"you", "me", "system", "admin", "bot", "meta ai", "error", "warning", "warn", "info", "debug",
                 "note", "status", "update", "reminder", "agenda", "meeting", "call", "lunch", "break", "deadline"}
_ASSIGN = re.compile(r"(?i)\b(?:\w*?_)?(pass(?:word|wd)?|pwd|secret|token|api[_-]?key|access[_-]?key|"
                     r"auth[_-]?token)\w*[\"']?\s*[:=]\s*[\"']?([^\s\"',;]+)")
# NOTE: a regex for written dates ("18 March 2027") was tried and reverted (2026-12-17):
# the identical shape appears in clean news/prose ("signed the deal on December 16, 2026") and in
# private dates (DOB, joining date), with no reliable context signal distinguishing the two found
# in time. Reverting keeps clean_fp_rate at 0; PRIVATE_DATE recall on unseen wording is model-only.


def scan(text: str) -> list[Span]:
    spans: set[Span] = set()

    def add(start, end, typ):
        spans.add(Span(start, end, typ, "regex"))

    for typ, rx in _SIMPLE:
        for m in rx.finditer(text):
            if not is_dummy(m.group()):
                add(m.start(), m.end(), typ)

    for m in _EMAIL.finditer(text):
        e = m.group()
        if not (_DUMMY_EMAIL_DOMAINS.search(e) or is_dummy(e) or e.lower().startswith("git@")):
            add(m.start(), m.end(), "EMAIL")

    for m in _SK_TEST.finditer(text):  # test keys are still credentials unless obviously fake
        if not is_dummy(m.group()) and entropy(m.group(1)) >= 3.0:
            add(m.start(), m.end(), "API_SECRET")

    for m in _AADHAAR.finditer(text):
        digits = re.sub(r"\D", "", m.group())
        ctx = text[max(0, m.start() - 40):m.start()]
        if verhoeff_ok(digits) or _AADHAAR_CTX.search(ctx):
            add(m.start(), m.end(), "GOV_ID")

    for m in _CARD.finditer(text):
        digits = re.sub(r"\D", "", m.group())
        if 13 <= len(digits) <= 19 and luhn_ok(digits) and not is_dummy(digits):
            add(m.start(), m.end(), "FINANCIAL_ID")

    for m in _CURL_USER_PW.finditer(text):
        if not is_dummy(m.group(1)):
            add(m.start(1), m.end(1), "CREDENTIAL")

    for m in _DB_URI_PW.finditer(text):
        if not is_dummy(m.group(1)):
            add(m.start(1), m.end(1), "CREDENTIAL")

    for m in _ASSIGN.finditer(text):
        key, val = m.group(1).lower(), m.group(2)
        if is_dummy(val) or len(val) < 4:
            continue
        typ = "CREDENTIAL" if key.startswith(("pass", "pwd")) else "API_SECRET"
        add(m.start(2), m.end(2), typ)

    for m in _CHAT_SPEAKER.finditer(text):
        g = next(i for i in (1, 2, 3) if m.group(i))
        if m.group(g).lower() not in _NOT_SPEAKERS and not is_dummy(m.group(g)):
            add(m.start(g), m.end(g), "PERSON")

    for m in _PAN_SPACED.finditer(text):
        if _PAN_CTX.search(text[max(0, m.start() - 40):m.start()]) and not is_dummy(m.group()):
            add(m.start(), m.end(), "GOV_ID")

    return sorted(spans, key=lambda s: (s.start, -s.end))
