"""Deterministic sanity filter for MODEL spans (never applied to regex spans).
Drops only values that are certainly not private, so a wrong model guess can't over-mask:
placeholders, bare variable names, loopback addresses, and hashes/UUIDs not typed as critical.
Method: type-specific heuristics to cut false positives (see docs/08-research-and-fixes.md)."""
import re

from .scanner import is_dummy
from .taxonomy import RISK

_ENV_NAME = re.compile(r"[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+")        # GITHUB_TOKEN, DB_PASSWORD (a name, not a value)
_LOOPBACK = re.compile(r"(?:localhost|127(?:\.\d{1,3}){3}|0\.0\.0\.0|::1)(?::\d{1,5})?(?:/\S*)?", re.I)
# needs at least one a-f letter: an all-digit value (Aadhaar, phone, account) is never treated as a hash
_HEX_ID = re.compile(r"(?:sha256:)?(?=[0-9a-f]*[a-f])[0-9a-f]{7,64}"
                     r"|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
_TIME = r"\d{1,2}:\d{2}(?::\d{2})?\s*(?:[ap]\.?m\.?)?"
# bare time, chat-export timestamp ("12/09/26, 8:15 pm"), or a lone month/weekday: identifies nobody
_NOT_A_PRIVATE_DATE = re.compile(
    rf"(?:\d{{1,4}}[/.-]\d{{1,2}}[/.-]\d{{2,4}},?\s*)?{_TIME}"
    r"|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*|(?:mon|tues|wednes|thurs|fri|satur|sun)day", re.I)


def keep_model_span(value: str, typ: str) -> bool:
    """Drop only values that are never private. A wrong *type* must never cause a leak (an account number
    the model calls FINANCIAL_AMT is still masked), so there are no type/shape rules here."""
    v = value.strip()
    if is_dummy(v) or _ENV_NAME.fullmatch(v) or _LOOPBACK.fullmatch(v):
        return False
    if typ == "PRIVATE_DATE" and _NOT_A_PRIVATE_DATE.fullmatch(v):
        return False
    if typ == "INTERNAL_NET" and re.search(r"\s", v) and not re.search(r"\d", v):
        return False  # "your local .env": no IP/host/URL has spaces and no digits
    if _HEX_ID.fullmatch(v) and RISK.get(typ) != "CRITICAL":
        return False  # git SHAs / UUIDs / digests, unless the model calls them a critical type
    return True
