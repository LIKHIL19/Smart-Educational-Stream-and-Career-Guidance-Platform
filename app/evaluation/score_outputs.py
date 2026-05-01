import json
import pandas as pd
from pathlib import Path

OUTPUT_DIR = Path(__file__).resolve().parents[2] / "outputs" / "ablation"
PRED_PATH = OUTPUT_DIR / "predictions.csv"
OUT_METRICS = OUTPUT_DIR / "metrics_rescored.json"

def split_pipe(s: str):
    s = (s or "").strip()
    if not s:
        return set()
    return {x.strip().lower() for x in s.split("|") if x.strip()}

def prf1(pred, gold):
    if not gold and not pred:
        return 1.0
    if not gold and pred:
        return 0.0
    if gold and not pred:
        return 0.0
    tp = len(pred & gold)
    fp = len(pred - gold)
    fn = len(gold - pred)
    p = tp/(tp+fp) if (tp+fp) else 0.0
    r = tp/(tp+fn) if (tp+fn) else 0.0
    return (2*p*r/(p+r)) if (p+r) else 0.0

def main():
    df = pd.read_csv(PRED_PATH)

    metrics = []
    for mode, g in df.groupby("mode"):
        exact = 0
        total = len(g)
        f1s = []
        for _, r in g.iterrows():
            pred = {
                "streams": split_pipe(r["pred_streams"]),
                "careers": split_pipe(r["pred_careers"]),
                "exams": split_pipe(r["pred_exams"]),
                "gov": split_pipe(r["pred_gov_jobs"]),
            }
            gold = {
                "streams": split_pipe(r["gold_streams"]),
                "careers": split_pipe(r["gold_careers"]),
                "exams": split_pipe(r["gold_exams"]),
                "gov": split_pipe(r["gold_gov_jobs"]),
            }
            if pred == gold:
                exact += 1
            f1s.append((prf1(pred["streams"], gold["streams"]) +
                        prf1(pred["careers"], gold["careers"]) +
                        prf1(pred["exams"], gold["exams"]) +
                        prf1(pred["gov"], gold["gov"])) / 4.0)

        metrics.append({
            "mode": mode,
            "exact_match_accuracy": exact/total if total else 0.0,
            "macro_f1_overall": sum(f1s)/len(f1s) if f1s else 0.0
        })

    with open(OUT_METRICS, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    print("Saved:", OUT_METRICS)
    print(pd.DataFrame(metrics).sort_values("macro_f1_overall", ascending=False).to_string(index=False))

if __name__ == "__main__":
    main()