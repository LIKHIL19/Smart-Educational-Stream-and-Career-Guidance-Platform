import json
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Set, Tuple, Any

import pandas as pd
import numpy as np


# ------------------------------------------------------------
# Paths
# ------------------------------------------------------------
CHATBOT_APP_DIR = Path(__file__).resolve().parents[2]
DATASET_PATH = CHATBOT_APP_DIR / "data" / "career_guidance_eval_queries.csv"
OUTPUT_DIR = CHATBOT_APP_DIR / "outputs" / "ablation"

MODES = ["llm_only", "kg_only", "rag_only", "llm_rag", "llm_kg", "hybrid"]


# ------------------------------------------------------------
# Helper Functions
# ------------------------------------------------------------
def norm(text: str) -> str:
    return re.sub(r"\s+", " ", str(text).strip().lower())


def is_nan(value: Any) -> bool:
    try:
        return pd.isna(value)
    except Exception:
        return False


def to_text(value: Any) -> str:
    if value is None or is_nan(value):
        return ""
    return str(value).strip()


def split_pipe(value: Any) -> Set[str]:
    text = to_text(value)
    if not text:
        return set()
    return {norm(v) for v in text.split("|") if norm(v)}


def safe_list(value: Any) -> List[str]:
    """
    Robust conversion of any value to a clean list of strings.
    Handles NaN, NumPy arrays, lists, tuples, and scalars.
    """
    if value is None:
        return []

    # Handle pandas/NumPy NaN safely
    try:
        if isinstance(value, float) and pd.isna(value):
            return []
    except Exception:
        pass

    # Handle NumPy arrays
    if isinstance(value, np.ndarray):
        value = value.tolist()

    # Handle lists or tuples
    if isinstance(value, (list, tuple)):
        result = []
        for item in value:
            if item is None:
                continue
            item_str = str(item).strip()
            if item_str:
                result.append(item_str)
        return result

    # Handle strings
    if isinstance(value, str):
        value = value.strip()
        if not value:
            return []
        if "|" in value:
            return [v.strip() for v in value.split("|") if v.strip()]
        if "," in value:
            return [v.strip() for v in value.split(",") if v.strip()]
        return [value]

    # Fallback for any other type
    return [str(value).strip()]


def now_ms() -> float:
    return time.perf_counter() * 1000


def ensure_dir(path: Path):
    path.mkdir(parents=True, exist_ok=True)


# ------------------------------------------------------------
# Pipeline Loader
# ------------------------------------------------------------
def load_pipeline():
    try:
        from app.services.pipeline_service import get_response
        return get_response
    except Exception:
        return None


PIPELINE_FN = load_pipeline()


def call_pipeline(query: str, mode: str) -> str:
    if PIPELINE_FN is None:
        return json.dumps({
            "mode": mode,
            "streams": [],
            "careers": [],
            "exams": [],
            "gov_jobs": [],
            "answer": "PIPELINE_NOT_FOUND"
        })

    try:
        return PIPELINE_FN(query, mode=mode)
    except TypeError:
        try:
            return PIPELINE_FN(query, mode)
        except TypeError:
            return PIPELINE_FN(query)
    except Exception as e:
        return json.dumps({
            "mode": mode,
            "streams": [],
            "careers": [],
            "exams": [],
            "gov_jobs": [],
            "answer": f"PIPELINE_ERROR: {str(e)}"
        })


# ------------------------------------------------------------
# Vocabulary Builder
# ------------------------------------------------------------
@dataclass
class Vocab:
    streams: Set[str]
    careers: Set[str]
    exams: Set[str]
    gov_jobs: Set[str]


def build_vocab(df: pd.DataFrame) -> Vocab:
    streams, careers, exams, gov_jobs = set(), set(), set(), set()

    for _, row in df.iterrows():
        streams |= split_pipe(row.get("expected_streams", ""))
        careers |= split_pipe(row.get("expected_careers", ""))
        exams |= split_pipe(row.get("expected_exams", ""))
        gov_jobs |= split_pipe(row.get("expected_gov_jobs", ""))

    return Vocab(streams, careers, exams, gov_jobs)


# ------------------------------------------------------------
# Parse Pipeline JSON Output
# ------------------------------------------------------------
def parse_pipeline_json(response_text: str) -> Dict[str, Set[str]]:
    try:
        data = json.loads(response_text)
    except Exception:
        return {"streams": set(), "careers": set(), "exams": set(), "gov_jobs": set()}

    return {
        "streams": {norm(x) for x in safe_list(data.get("streams", []))},
        "careers": {norm(x) for x in safe_list(data.get("careers", []))},
        "exams": {norm(x) for x in safe_list(data.get("exams", []))},
        "gov_jobs": {norm(x) for x in safe_list(data.get("gov_jobs", []))}
    }


# ------------------------------------------------------------
# Evaluation Metrics
# ------------------------------------------------------------
def precision_recall_f1(pred: Set[str], gold: Set[str]) -> Tuple[float, float, float]:
    if not pred and not gold:
        return 1.0, 1.0, 1.0
    if not pred or not gold:
        return 0.0, 0.0, 0.0

    tp = len(pred & gold)
    fp = len(pred - gold)
    fn = len(gold - pred)

    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return precision, recall, f1


def exact_match(pred: Dict[str, Set[str]], gold: Dict[str, Set[str]]) -> bool:
    return all(pred[k] == gold[k] for k in gold)


# ------------------------------------------------------------
# Main Execution
# ------------------------------------------------------------
def main():
    if not DATASET_PATH.exists():
        raise FileNotFoundError(f"Dataset not found: {DATASET_PATH}")

    ensure_dir(OUTPUT_DIR)

    df = pd.read_csv(DATASET_PATH)
    vocab = build_vocab(df)

    prediction_rows = []
    metrics_rows = []

    for mode in MODES:
        exact_hits = 0
        f1_streams, f1_careers, f1_exams, f1_gov = [], [], [], []

        for _, row in df.iterrows():
            query_id = to_text(row.get("query_id"))
            query_text = to_text(row.get("query_text"))

            gold = {
                "streams": split_pipe(row.get("expected_streams")),
                "careers": split_pipe(row.get("expected_careers")),
                "exams": split_pipe(row.get("expected_exams")),
                "gov_jobs": split_pipe(row.get("expected_gov_jobs")),
            }

            start = now_ms()
            response = call_pipeline(query_text, mode)
            latency = now_ms() - start

            pred = parse_pipeline_json(response)

            if exact_match(pred, gold):
                exact_hits += 1

            _, _, f1_s = precision_recall_f1(pred["streams"], gold["streams"])
            _, _, f1_c = precision_recall_f1(pred["careers"], gold["careers"])
            _, _, f1_e = precision_recall_f1(pred["exams"], gold["exams"])
            _, _, f1_g = precision_recall_f1(pred["gov_jobs"], gold["gov_jobs"])

            f1_streams.append(f1_s)
            f1_careers.append(f1_c)
            f1_exams.append(f1_e)
            f1_gov.append(f1_g)

            prediction_rows.append({
                "query_id": query_id,
                "mode": mode,
                "query_text": query_text,
                "latency_ms": round(latency, 2),
                "response_json": response,
                "pred_streams": "|".join(sorted(pred["streams"])),
                "pred_careers": "|".join(sorted(pred["careers"])),
                "pred_exams": "|".join(sorted(pred["exams"])),
                "pred_gov_jobs": "|".join(sorted(pred["gov_jobs"])),
                "gold_streams": "|".join(sorted(gold["streams"])),
                "gold_careers": "|".join(sorted(gold["careers"])),
                "gold_exams": "|".join(sorted(gold["exams"])),
                "gold_gov_jobs": "|".join(sorted(gold["gov_jobs"])),
            })

        metrics_rows.append({
            "mode": mode,
            "exact_match_accuracy": exact_hits / len(df),
            "macro_f1_streams": sum(f1_streams) / len(f1_streams),
            "macro_f1_careers": sum(f1_careers) / len(f1_careers),
            "macro_f1_exams": sum(f1_exams) / len(f1_exams),
            "macro_f1_gov_jobs": sum(f1_gov) / len(f1_gov),
        })

    pd.DataFrame(prediction_rows).to_csv(OUTPUT_DIR / "predictions.csv", index=False)
    pd.DataFrame(metrics_rows).to_json(OUTPUT_DIR / "metrics.json", orient="records", indent=2)
    pd.DataFrame(prediction_rows)[["mode", "query_id", "latency_ms"]].to_csv(
        OUTPUT_DIR / "latency.csv", index=False
    )

    print("\nAblation completed successfully.")
    print(f"Results saved to: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()