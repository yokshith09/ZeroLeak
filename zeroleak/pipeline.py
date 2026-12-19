"""protect() = Stage 0-4 end to end. restore() lives on the Vault."""
import re
from collections import Counter
from dataclasses import dataclass, field

from .align import locate, merge
from .filters import keep_model_span
from .model import chunk_text
from .scanner import _EMAIL, _SIMPLE, scan
from .taxonomy import Span, allowed
from .vault import Vault


_GOV_SHAPES = [rx for t, rx in _SIMPLE if t == "GOV_ID"]  # PAN, GSTIN
_AADHAAR_SHAPE = re.compile(r"\d{12}")
_OCR_TO_DIGIT = str.maketrans({"O": "0", "o": "0", "l": "1", "I": "1", "B": "8", "S": "5"})
_NAME_WORD = re.compile(r"[A-Z][^\W\d_]{2,}")
_TITLES = {"Mrs", "Shri", "Smt", "Sri", "Prof", "Doctor", "Madam", "Sir"}


def _relabel(text: str, s: Span) -> Span:
    """'J W X C J 1 9 4 0 C' typed FINANCIAL_ID -> GOV_ID; model GOV_ID not matching Aadhaar/PAN/GSTIN -> FINANCIAL_ID."""
    v = re.sub(r"[\s.-]", "", text[s.start:s.end])
    if s.type != "GOV_ID" and any(rx.fullmatch(v) for rx in _GOV_SHAPES):
        return Span(s.start, s.end, "GOV_ID", s.source)
    if s.type == "GOV_ID" and s.source == "model" and not any(rx.fullmatch(v) for rx in _GOV_SHAPES) \
            and not _AADHAAR_SHAPE.fullmatch(v.translate(_OCR_TO_DIGIT)):  # OCR noise swaps digits for look-alikes
        return Span(s.start, s.end, "FINANCIAL_ID", s.source)
    if s.type != "EMAIL" and s.source == "model" and _EMAIL.fullmatch(text[s.start:s.end].strip()):
        return Span(s.start, s.end, "EMAIL", s.source)
    return s


_NEXT_NAME = re.compile(r"[ \t]([A-Z][^\W\d_]{1,})(?!\w)")


def _extend_person(text: str, s: Span) -> Span:
    """Model found 'Nandini' inside 'Nandini Dutta': take the following capitalised word too (surname)."""
    m = _NEXT_NAME.match(text, s.end)
    if s.type == "PERSON" and s.source == "model" and m and " " not in text[s.start:s.end] and m.group(1) not in _TITLES:
        return Span(s.start, m.end(), s.type, s.source)
    return s


def _extend_secret(text: str, s: Span) -> Span:
    """Model copied 'Falcon$8833' from 'Falcon$8833?': secrets have no spaces, so take the whole token."""
    if s.type in ("CREDENTIAL", "API_SECRET") and s.source == "model":
        end = s.end
        while end < len(text) and not text[end].isspace() and text[end] not in "'\"),;":
            end += 1
        return Span(s.start, end, s.type, s.source)
    return s


def _name_followups(text: str, spans: list[Span]) -> list[Span]:
    """After 'Farah Gill' is found, later bare 'Farah' / 'Gill' are the same person (coreference).
    Case-sensitive, word-bounded, capitalised parts of multi-word names only."""
    multi ={w for s in spans if s.type == "PERSON" and len(text[s.start:s.end].split()) > 1
             for w in text[s.start:s.end].split() if _NAME_WORD.fullmatch(w)} - _TITLES
    return [Span(m.start(), m.end(), "PERSON", "model")
            for w in multi for m in re.finditer(rf"(?<!\w){re.escape(w)}(?!\w)", text)]


@dataclass
class ProtectResult:
    masked: str
    spans: list[Span]
    placeholders: list[str]
    report: dict = field(default_factory=dict)  # types/counts/flags only, never raw values (G7)


def protect(text: str, mode: str = "BALANCED", model=None, vault: Vault | None = None,
            use_regex: bool = True) -> ProtectResult:
    """model: callable(chunk) -> [{"text","type"}], or None for regex-only. Regex and model run
    independently (no hints passed between them) and are merged afterwards.
    use_regex=False is for evaluating the model alone (baseline tables), never for real use."""
    vault = vault if vault is not None else Vault()
    allowed("PERSON", mode)  # validates mode early
    warnings: list[str] = []
    regex = scan(text) if use_regex and text.strip() else []
    found, unverified, filtered = list(regex), 0, 0

    if model is None:
        warnings.append("model unavailable: regex-only mode (contextual PII will be missed)")
    elif text.strip():
        for off, chunk in chunk_text(text):
            end = off + len(chunk)
            try:
                items = model(chunk)
            except Exception as e:  # G1/G2: never fail open, keep regex results
                warnings.append(f"model failed on chunk at {off} ({type(e).__name__}); regex-only there")
                continue
            for it in items:
                if not keep_model_span(it["text"], it["type"]):  # certainly-not-private values
                    filtered += 1
                    continue
                if not locate(text, it["text"], off, end):  # must exist where the model looked
                    unverified += 1
                    continue
                found += [Span(s, e, it["type"], "model") for s, e in locate(text, it["text"])]  # mask all occurrences

    found = [_extend_secret(text, _extend_person(text, _relabel(text, s))) for s in found]
    found += _name_followups(text, found)
    # policy BEFORE merge: a dropped long span must not swallow a kept short one (edge case D12)
    spans = merge([s for s in found if allowed(s.type, mode)])
    masked, phs, ambiguous = vault.mask(text, spans)
    report = {"mode": mode, "model_used": model is not None, "masked": len(spans),
              "counts_by_type": dict(Counter(s.type for s in spans)),
              "unverified_model_spans": unverified, "filtered_model_spans": filtered,
              "ambiguous": ambiguous, "warnings": warnings}
    return ProtectResult(masked, spans, phs, report)
