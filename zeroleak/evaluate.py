"""Run one system on the frozen test set and save metrics.

    python -m zeroleak.evaluate --system regex
    python -m zeroleak.evaluate --system model       --model-url http://127.0.0.1:8080   # model alone
    python -m zeroleak.evaluate --system model+regex --model-url http://127.0.0.1:8080   # shipped hybrid
Detection is scored in STRICT mode so policy filtering never hides a miss.
"""
import argparse
import json
import time
from pathlib import Path

from .metrics import evaluate
from .model import LlamaServerModel
from .pipeline import protect


def run(system: str, test_dir: Path, model=None) -> dict:
    out = {"system": system, "date": time.strftime("%Y-%m-%d %H:%M"), "splits": {}}
    all_cases, t0 = [], time.perf_counter()
    for path in sorted(test_dir.glob("*.jsonl")):
        cases = []
        for line in open(path, encoding="utf-8"):
            row = json.loads(line)
            res = protect(row["text"], "STRICT", model if system != "regex" else None,
                          use_regex=system != "model")
            cases.append({"text": row["text"], "gold": row["spans"], "pred": res.spans})
        m = evaluate(cases)
        m.pop("per_type") if path.stem != "all" else None
        out["splits"][path.stem] = m
        all_cases += cases
    out["overall"] = evaluate(all_cases)
    out["seconds_per_case"] = round((time.perf_counter() - t0) / max(1, len(all_cases)), 4)
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--system", required=True, choices=["regex", "model", "model+regex"])
    ap.add_argument("--test-dir", default="data/test")
    ap.add_argument("--model-url")
    ap.add_argument("--out-dir", default="results")
    ap.add_argument("--tag", default="", help="e.g. base / run1, so results don't overwrite each other")
    a = ap.parse_args(argv)
    model = LlamaServerModel(a.model_url) if a.model_url else None
    if a.system != "regex" and model is None:
        ap.error("--model-url is required for model systems")
    res = run(a.system, Path(a.test_dir), model)
    Path(a.out_dir).mkdir(exist_ok=True)
    res["tag"] = a.tag
    path = Path(a.out_dir) / f"{a.system.replace('+', '_')}{'_' + a.tag if a.tag else ''}.json"
    path.write_text(json.dumps(res, indent=2), encoding="utf-8")
    o = res["overall"]
    f3 = lambda v: "n/a" if v is None else f"{v:.3f}"
    print(f"{a.system}[{a.tag}]: macro_f1={o['macro_f1']:.3f} CLR={f3(o['critical_leak_rate'])} "
          f"FP0={o['clean_fp_rate']:.3f} n={o['n_cases']} -> {path}")
    for name, m in res["splits"].items():
        clr = "n/a" if m["critical_leak_rate"] is None else f"{m['critical_leak_rate']:.3f}"
        print(f"  {name:<18} macro_f1={m['macro_f1']:.3f} CLR={clr}")


if __name__ == "__main__":
    main()
