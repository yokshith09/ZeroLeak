"""15-type taxonomy, risk tiers and policy modes. Policy lives here, never in the model."""
from dataclasses import dataclass

RISK = {
    "GOV_ID": "CRITICAL", "FINANCIAL_ID": "CRITICAL", "CREDENTIAL": "CRITICAL", "API_SECRET": "CRITICAL",
    "PERSON": "HIGH", "INDIRECT_PII": "HIGH", "EMAIL": "HIGH", "PHONE": "HIGH", "ADDRESS": "HIGH",
    "MEDICAL_PHI": "HIGH", "INTERNAL_NET": "HIGH",
    "ORG_PRIVATE": "MEDIUM", "FINANCIAL_AMT": "MEDIUM", "USERNAME": "MEDIUM", "PRIVATE_DATE": "MEDIUM",
}
TYPES = frozenset(RISK)
RISK_RANK = {"CRITICAL": 3, "HIGH": 2, "MEDIUM": 1}

_CRITICAL = {t for t, r in RISK.items() if r == "CRITICAL"}
_HIGH = {t for t, r in RISK.items() if r == "HIGH"}
POLICY = {
    "STRICT": TYPES,
    "BALANCED": frozenset(_CRITICAL | _HIGH),
    "DEVELOPER": frozenset(_CRITICAL | {"INTERNAL_NET", "PERSON", "EMAIL", "PHONE", "USERNAME"}),
}


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    type: str
    source: str  # "regex" | "model"

    @property
    def risk(self) -> str:
        return RISK[self.type]


def allowed(span_type: str, mode: str) -> bool:
    if mode not in POLICY:
        raise ValueError(f"unknown mode {mode!r}; use one of {sorted(POLICY)}")
    return span_type in POLICY[mode]
