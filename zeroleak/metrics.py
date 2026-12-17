"""Eval metrics on the frozen test set. Case: {"text", "gold": [{"text","type"}], "pred": [Span]}."""
from collections import defaultdict

from .align import locate
from .taxonomy import RISK, TYPES


def _gold_offsets(case) -> list[tuple[int, int, str]]:
    return [(s, e, g["type"]) for g in case["gold"] for s, e in locate(case["text"], g["text"])]


def _covers(p, s, e) -> bool:
    return p.start <= s and p.end >= e


def evaluate(cases: list[dict]) -> dict:
    tp, fp, fn = defaultdict(int), defaultdict(int), defaultdict(int)
    crit_total = crit_missed = clean_total = clean_fp = 0
    for c in cases:
        gold, pred = _gold_offsets(c), c["pred"]
        if not c["gold"]:
            clean_total += 1
            clean_fp += bool(pred)
        for s, e, t in gold:
            covered_any = any(_covers(p, s, e) for p in pred)       # leak metric ignores type
            if RISK[t] == "CRITICAL":
                crit_total += 1
                crit_missed += not covered_any
            if any(_covers(p, s, e) and p.type == t for p in pred):
                tp[t] += 1
            else:
                fn[t] += 1
        for p in pred:
            if not any(_covers(p, s, e) and p.type == t for s, e, t in gold):
                fp[p.type] += 1

    per_type = {}
    for t in sorted(TYPES):
        if tp[t] + fp[t] + fn[t] == 0:
            continue
        P = tp[t] / (tp[t] + fp[t]) if tp[t] + fp[t] else 0.0
        R = tp[t] / (tp[t] + fn[t]) if tp[t] + fn[t] else 0.0
        per_type[t] = {"p": P, "r": R, "f1": 2 * P * R / (P + R) if P + R else 0.0, "n_gold": tp[t] + fn[t]}
    return {
        "macro_f1": sum(v["f1"] for v in per_type.values()) / len(per_type) if per_type else 0.0,
        "critical_leak_rate": crit_missed / crit_total if crit_total else None,
        "clean_fp_rate": clean_fp / clean_total if clean_total else None,
        "n_cases": len(cases), "per_type": per_type,
    }
