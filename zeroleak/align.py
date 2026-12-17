"""Stage 3: verify model spans exist in the text, place them by offset, merge with regex spans."""
import re

from .taxonomy import RISK_RANK, Span

_SEP = r"[\s\-_.]*"


def _bounded(pattern: str, needle: str) -> str:
    left = r"(?<!\w)" if re.match(r"\w", needle[0]) else ""
    right = r"(?!\w)" if re.match(r"\w", needle[-1]) else ""
    return left + pattern + right


def locate(text: str, needle: str, lo: int = 0, hi: int | None = None) -> list[tuple[int, int]]:
    """All occurrences of `needle` in text[lo:hi]; case-insensitive, word-bounded,
    then separator-tolerant ('234567890124' finds '2345 6789 0124'). [] = hallucinated span."""
    needle = needle.strip()
    if len(needle) < 2:
        return []
    hi = len(text) if hi is None else hi
    rx = re.compile(_bounded(re.escape(needle), needle), re.I)
    hits = [(m.start(), m.end()) for m in rx.finditer(text, lo, hi)]
    if hits:
        return hits
    chars = [c for c in needle if not (c.isspace() or c in "-_.")]
    if len(chars) < 2:
        return []
    rx = re.compile(_bounded(_SEP.join(map(re.escape, chars)), needle), re.I)
    return [(m.start(), m.end()) for m in rx.finditer(text, lo, hi)]


def merge(spans: list[Span]) -> list[Span]:
    """Non-overlapping result: longest wins, then higher risk, then regex over model."""
    ranked = sorted(set(spans), key=lambda s: (-(s.end - s.start), -RISK_RANK[s.risk], s.source != "regex", s.start))
    kept: list[Span] = []
    for s in ranked:  # ponytail: O(n^2) overlap check; fine for clipboard-sized inputs, use an interval tree if docs get huge
        if all(s.end <= k.start or s.start >= k.end for k in kept):
            kept.append(s)
    return sorted(kept, key=lambda s: s.start)
