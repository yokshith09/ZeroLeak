"""Stage 4: offset masking, in-RAM vault with TTL, fuzzy restore."""
import re
import time
from dataclasses import dataclass, field

from .taxonomy import TYPES, Span

_EXACT_TOKEN = re.compile(r"«([A-Z_]+)_(\d+)»")
_TYPE_ALT = "|".join(sorted((t.replace("_", "[ _]?") for t in TYPES), key=len, reverse=True))
_FUZZY_TOKEN = re.compile(
    rf"(?P<open>[«\[<{{(]\s*)?\b(?P<type>{_TYPE_ALT})(?P<sep>[ _-]?)(?P<num>\d+)\b(?P<close>\s*[»\]>}})])?", re.I)


class VaultExpired(RuntimeError):
    pass


@dataclass
class RestoreResult:
    text: str
    restored: int
    unknown_tokens: list[str] = field(default_factory=list)
    missing_tokens: list[str] = field(default_factory=list)


def _norm(typ: str, value: str) -> str:
    v = value.casefold()
    if typ in ("PERSON", "INDIRECT_PII", "ORG_PRIVATE", "ADDRESS", "MEDICAL_PHI"):
        return " ".join(v.split())
    return re.sub(r"[^0-9a-z@]", "", v) or v  # IDs/phones/keys: ignore spacing and punctuation


class Vault:
    """Placeholder <-> value map kept in memory only. One vault = one session.
    Best-effort only: Python cannot securely wipe strings from RAM (edge case G4)."""

    def __init__(self, ttl_seconds: float = 1800, clock=time.monotonic):
        self._ttl, self._clock = ttl_seconds, clock
        self.shred()

    # --- lifecycle -----------------------------------------------------------
    def shred(self) -> None:
        self._value: dict[str, str] = {}          # «TYPE_N» -> canonical value
        self._by_key: dict[tuple, str] = {}       # (type, normalized value) -> «TYPE_N»
        self._next: dict[str, int] = {}
        self._reserved: set[str] = set()          # placeholders that already existed in user text
        self._created = self._clock()

    def _alive(self) -> None:
        if self._clock() - self._created > self._ttl:
            self.shred()
            raise VaultExpired("session expired; original values were wiped. Protect the text again.")

    # --- masking ---------------------------------------------------------------
    def _new(self, typ: str) -> str:
        n = self._next.get(typ, 0)
        while True:
            n += 1
            ph = f"«{typ}_{n}»"
            if ph not in self._reserved:
                self._next[typ] = n
                return ph

    def _placeholder(self, typ: str, value: str, ambiguous: list[str]) -> str:
        key = (typ, _norm(typ, value))
        if key in self._by_key:
            return self._by_key[key]
        ph = None
        if typ == "PERSON":  # "Ananya" <-> "Ananya Rao": reuse only if exactly one known person matches
            words = set(key[1].split())
            matches = {p for (t, n), p in self._by_key.items()
                       if t == "PERSON" and (words <= set(n.split()) or set(n.split()) <= words)}
            if len(matches) == 1:
                ph = matches.pop()
            elif len(matches) > 1:
                ambiguous.append(typ)
        ph = ph or self._new(typ)
        self._by_key[key] = ph
        if len(value) > len(self._value.get(ph, "")):  # canonical value = longest form seen
            self._value[ph] = value
        return ph

    def mask(self, text: str, spans: list[Span]) -> tuple[str, list[str], list[str]]:
        """spans must be non-overlapping (align.merge). Returns (masked, placeholder per span, ambiguous)."""
        self._alive()
        self._reserved |= {m.group() for m in _EXACT_TOKEN.finditer(text)}
        out, phs, ambiguous, pos = [], [], [], 0
        for s in sorted(spans, key=lambda s: s.start):
            ph = self._placeholder(s.type, text[s.start:s.end], ambiguous)
            out += [text[pos:s.start], ph]
            phs.append(ph)
            pos = s.end
        out.append(text[pos:])
        return "".join(out), phs, ambiguous

    # --- restore ---------------------------------------------------------------
    def restore(self, reply: str) -> RestoreResult:
        self._alive()
        seen, unknown, count = set(), [], 0

        def sub(m: re.Match) -> str:
            nonlocal count
            bracketed = bool(m["open"] or m["close"])
            if not bracketed and m["sep"] == " ":  # bare "Person 1" may be ordinary prose: leave it
                return m.group()
            key = re.sub(r"[ _]", "", m["type"]).upper() + m["num"]
            ph = next((p for p in self._value if p.strip("«»").replace("_", "") == key), None)
            if ph:
                seen.add(ph)
                count += 1
                return self._value[ph]
            if not any(r.strip("«»").replace("_", "") == key for r in self._reserved):
                unknown.append(m.group())
            return m.group()

        text = _FUZZY_TOKEN.sub(sub, reply)
        return RestoreResult(text, count, unknown, sorted(set(self._value) - seen))
