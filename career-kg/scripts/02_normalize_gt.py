import os
import json
import re
from pathlib import Path
import pandas as pd

# =========================
# CONFIG
# =========================

BASE = Path(r"C:\PROJECTS\MINOR PROJECT\career_guidence_code\career-kg\data")
IN_DIR = BASE / "01_cleaned"
OUT_DIR = BASE / "02_normalized"
NODES_DIR = OUT_DIR / "nodes"
EDGES_DIR = OUT_DIR / "edges"
REPORTS_DIR = OUT_DIR / "reports"

for d in [NODES_DIR, EDGES_DIR, REPORTS_DIR]:
    d.mkdir(parents=True, exist_ok=True)

FOLDERS = {
    "careers": IN_DIR / "careers",
    "streams": IN_DIR / "Streams",
    "subjects": IN_DIR / "Subjects",
    "exams": IN_DIR / "Exams",
    "govt_jobs": IN_DIR / "Govt Jobs",
}

STAGES_FILE = IN_DIR / "stages_table_CLEAN.csv"
STREAM_GROUPS_FILE = IN_DIR / "stream_groups.csv"
STREAM_TO_GROUP_FILE = IN_DIR / "stream_to_group.csv"
CAREER_TO_GROUP_FILE = IN_DIR / "career_to_group.csv"


# =========================
# HELPERS
# =========================

def read_any(path: Path) -> pd.DataFrame:
    suffix = "".join(path.suffixes).lower()
    if suffix.endswith(".csv"):
        return pd.read_csv(path, encoding="utf-8", engine="python")
    # excel-like (should not happen in cleaned, but safe)
    try:
        return pd.read_excel(path)
    except Exception:
        return pd.read_csv(path, encoding="utf-8", engine="python")

def list_clean_files(folder: Path):
    if not folder.exists():
        return []
    files = []
    for p in folder.glob("*"):
        if p.is_file() and p.name.lower().endswith(".csv"):
            # only *_CLEAN.csv files typically
            files.append(p)
    return sorted(files)

def first_existing_col(df: pd.DataFrame, candidates):
    for c in candidates:
        if c in df.columns:
            return c
    return None

def guess_id_col(df: pd.DataFrame):
    # Prefer explicit known IDs
    for cand in ["stream_id", "career_id", "exam_id", "job_id", "id"]:
        if cand in df.columns:
            return cand
    # else choose a column that ends with _id
    id_cols = [c for c in df.columns if str(c).lower().endswith("_id")]
    return id_cols[0] if id_cols else None

def guess_name_col(df: pd.DataFrame):
    for cand in ["name", "stream_name", "career_name", "exam_name", "job_name", "title"]:
        if cand in df.columns:
            return cand
    # else pick first col containing "name"
    name_cols = [c for c in df.columns if "name" in str(c).lower()]
    return name_cols[0] if name_cols else None

def normalize_str(x):
    if pd.isna(x):
        return None
    s = str(x).strip()
    return s if s != "" else None

def safe_concat(dfs):
    dfs = [d for d in dfs if d is not None and len(d) > 0]
    if not dfs:
        return pd.DataFrame()
    return pd.concat(dfs, ignore_index=True)

def write_csv(df: pd.DataFrame, path: Path):
    df.to_csv(path, index=False)

def report_add(missing_rows, entity, reason, row_dict):
    missing_rows.append({
        "entity": entity,
        "reason": reason,
        **{k: str(v) for k, v in row_dict.items()}
    })

def unique_df(df: pd.DataFrame, key_cols):
    if df.empty:
        return df
    return df.drop_duplicates(subset=key_cols, keep="first")


# =========================
# LOAD STAGES + GROUPS (nodes)
# =========================

def build_nodes_stage():
    if not STAGES_FILE.exists():
        raise FileNotFoundError(f"Missing stages file: {STAGES_FILE}")

    df = read_any(STAGES_FILE)
    # Must have stage_id_canonical or stage_id
    stage_id_col = first_existing_col(df, ["stage_id_canonical", "stage_id"])
    if not stage_id_col:
        raise ValueError("stages_table_CLEAN.csv must have stage_id or stage_id_canonical")

    df = df.copy()
    df["stage_id"] = df[stage_id_col].map(normalize_str)
    # keep other columns as properties
    out = df.dropna(subset=["stage_id"]).drop_duplicates(subset=["stage_id"])
    return out

def build_nodes_stream_group():
    if STREAM_GROUPS_FILE.exists():
        df = read_any(STREAM_GROUPS_FILE)
        gid = first_existing_col(df, ["group_id"])
        gname = first_existing_col(df, ["group_name", "name"])
        if gid and gname:
            out = df[[gid, gname]].rename(columns={gid: "group_id", gname: "group_name"})
            out["group_id"] = out["group_id"].map(normalize_str)
            out["group_name"] = out["group_name"].map(normalize_str)
            out = out.dropna(subset=["group_id"]).drop_duplicates(subset=["group_id"])
            return out
    # fallback
    return pd.DataFrame([{"group_id": "G001", "group_name": "Any"}])


# =========================
# STREAMS (nodes + edges)
# =========================

def build_nodes_stream_and_edges_stage_has_stream():
    files = list_clean_files(FOLDERS["streams"])
    dfs = []
    edge_rows = []
    missing = []

    for p in files:
        df = read_any(p)
        if df.empty:
            continue

        id_col = first_existing_col(df, ["stream_id"]) or guess_id_col(df)
        name_col = guess_name_col(df)
        stage_col = first_existing_col(df, ["stage_id_canonical", "stage_id", "stage"])

        if not id_col:
            report_add(missing, "Stream", "No stream_id column found", {"file": p.name})
            continue

        tmp = df.copy()
        tmp["stream_id"] = tmp[id_col].map(normalize_str)
        tmp["stream_name"] = tmp[name_col].map(normalize_str) if name_col else None
        tmp["stage_id"] = tmp[stage_col].map(normalize_str) if stage_col else None
        tmp["source_file"] = p.name

        # stream node = keep all cols, but ensure stream_id exists
        stream_nodes = tmp.dropna(subset=["stream_id"])
        dfs.append(stream_nodes)

        # edge Stage->Stream if stage_id present
        if stage_col:
            for _, r in stream_nodes.iterrows():
                if r.get("stage_id") and r.get("stream_id"):
                    edge_rows.append({
                        "from_stage_id": r["stage_id"],
                        "to_stream_id": r["stream_id"],
                        "source_file": p.name
                    })

    nodes = safe_concat(dfs)
    nodes = nodes.drop_duplicates(subset=["stream_id"])
    edges = pd.DataFrame(edge_rows).drop_duplicates()

    return nodes, edges, missing


def build_edges_stream_in_group():
    missing = []
    if not STREAM_TO_GROUP_FILE.exists():
        report_add(missing, "Edge", "stream_to_group.csv missing", {"file": str(STREAM_TO_GROUP_FILE)})
        return pd.DataFrame(), missing

    df = read_any(STREAM_TO_GROUP_FILE)
    if "stream_id" not in df.columns or "group_name" not in df.columns:
        report_add(missing, "Edge", "stream_to_group missing required cols", {"cols": list(df.columns)})
        return pd.DataFrame(), missing

    out = df.copy()
    out["stream_id"] = out["stream_id"].map(normalize_str)
    out["group_name"] = out["group_name"].map(normalize_str)
    out = out.dropna(subset=["stream_id", "group_name"]).drop_duplicates()

    # Convert group_name to group_id by joining stream_groups
    sg = build_nodes_stream_group()
    out = out.merge(sg, on="group_name", how="left")
    out.rename(columns={"group_id": "to_group_id"}, inplace=True)
    out["from_stream_id"] = out["stream_id"]
    out = out[["from_stream_id", "to_group_id", "group_name"]]
    out = out.dropna(subset=["to_group_id"]).drop_duplicates()

    return out, missing


# =========================
# CAREERS (nodes + edges)
# =========================

def build_nodes_career():
    files = list_clean_files(FOLDERS["careers"])
    dfs = []
    missing = []

    for p in files:
        df = read_any(p)
        if df.empty:
            continue

        id_col = first_existing_col(df, ["career_id"]) or guess_id_col(df)
        name_col = guess_name_col(df)

        if not id_col:
            report_add(missing, "Career", "No career_id column found", {"file": p.name})
            continue

        tmp = df.copy()
        tmp["career_id"] = tmp[id_col].map(normalize_str)
        tmp["career_name"] = tmp[name_col].map(normalize_str) if name_col else None
        tmp["source_file"] = p.name
        tmp = tmp.dropna(subset=["career_id"])

        dfs.append(tmp)

    nodes = safe_concat(dfs).drop_duplicates(subset=["career_id"])
    return nodes, missing

def build_edges_career_related_to_group():
    missing = []
    if not CAREER_TO_GROUP_FILE.exists():
        report_add(missing, "Edge", "career_to_group.csv missing", {"file": str(CAREER_TO_GROUP_FILE)})
        return pd.DataFrame(), missing

    df = read_any(CAREER_TO_GROUP_FILE)
    if "career_id" not in df.columns or "group_name" not in df.columns:
        report_add(missing, "Edge", "career_to_group missing required cols", {"cols": list(df.columns)})
        return pd.DataFrame(), missing

    out = df.copy()
    out["career_id"] = out["career_id"].map(normalize_str)
    out["group_name"] = out["group_name"].map(normalize_str)
    out = out.dropna(subset=["career_id", "group_name"]).drop_duplicates()

    sg = build_nodes_stream_group()
    out = out.merge(sg, on="group_name", how="left")
    out.rename(columns={"group_id": "to_group_id"}, inplace=True)
    out["from_career_id"] = out["career_id"]
    out = out[["from_career_id", "to_group_id", "group_name"]]
    out = out.dropna(subset=["to_group_id"]).drop_duplicates()

    return out, missing


# =========================
# EXAMS (nodes + edges)
# =========================

def build_nodes_exam_and_edges_stage_has_exam():
    files = list_clean_files(FOLDERS["exams"])
    dfs = []
    edge_rows = []
    missing = []

    for p in files:
        df = read_any(p)
        if df.empty:
            continue

        id_col = first_existing_col(df, ["exam_id"]) or guess_id_col(df)
        name_col = guess_name_col(df)
        stage_col = first_existing_col(df, ["stage_id_canonical", "stage_id", "stage"])

        if not id_col:
            # If no exam_id exists, create one deterministically from name + file row index
            if name_col:
                tmp = df.copy()
                tmp["exam_id"] = [f"EX_{p.stem}_{i+1:05d}" for i in range(len(tmp))]
            else:
                report_add(missing, "Exam", "No exam_id or exam_name; cannot build", {"file": p.name})
                continue
        else:
            tmp = df.copy()
            tmp["exam_id"] = tmp[id_col].map(normalize_str)

        tmp["exam_name"] = tmp[name_col].map(normalize_str) if name_col else None
        tmp["stage_id"] = tmp[stage_col].map(normalize_str) if stage_col else None
        tmp["source_file"] = p.name
        tmp = tmp.dropna(subset=["exam_id"])

        dfs.append(tmp.drop_duplicates(subset=["exam_id"]))

        if stage_col:
            for _, r in tmp.iterrows():
                if r.get("stage_id") and r.get("exam_id"):
                    edge_rows.append({
                        "from_stage_id": r["stage_id"],
                        "to_exam_id": r["exam_id"],
                        "source_file": p.name
                    })

    nodes = safe_concat(dfs).drop_duplicates(subset=["exam_id"])
    edges = pd.DataFrame(edge_rows).drop_duplicates()
    return nodes, edges, missing


# =========================
# GOVT JOBS (nodes + edges)
# =========================

def build_nodes_gov_job_and_edges_stage_has_gov_job():
    files = list_clean_files(FOLDERS["govt_jobs"])
    dfs = []
    edge_rows = []
    missing = []

    for p in files:
        df = read_any(p)
        if df.empty:
            continue

        id_col = first_existing_col(df, ["job_id"]) or guess_id_col(df)
        name_col = guess_name_col(df)
        stage_col = first_existing_col(df, ["stage_id_canonical", "stage_id", "stage"])

        tmp = df.copy()

        if not id_col:
            # Create deterministic job_id if missing
            if name_col:
                tmp["job_id"] = [f"JOB_{p.stem}_{i+1:05d}" for i in range(len(tmp))]
            else:
                report_add(missing, "GovJob", "No job_id or job_name; cannot build", {"file": p.name})
                continue
        else:
            tmp["job_id"] = tmp[id_col].map(normalize_str)

        tmp["job_name"] = tmp[name_col].map(normalize_str) if name_col else None
        tmp["stage_id"] = tmp[stage_col].map(normalize_str) if stage_col else None
        tmp["source_file"] = p.name
        tmp = tmp.dropna(subset=["job_id"])

        dfs.append(tmp.drop_duplicates(subset=["job_id"]))

        if stage_col:
            for _, r in tmp.iterrows():
                if r.get("stage_id") and r.get("job_id"):
                    edge_rows.append({
                        "from_stage_id": r["stage_id"],
                        "to_job_id": r["job_id"],
                        "source_file": p.name
                    })

    nodes = safe_concat(dfs).drop_duplicates(subset=["job_id"])
    edges = pd.DataFrame(edge_rows).drop_duplicates()
    return nodes, edges, missing


# =========================
# SUBJECTS (nodes + edge Stream->SubjectRequirement)
# =========================

def build_nodes_subject_and_edges_stream_requires_subject():
    files = list_clean_files(FOLDERS["subjects"])
    subj_rows = []
    edge_rows = []
    missing = []

    for p in files:
        df = read_any(p)
        if df.empty:
            continue

        # CASE 1: Your actual schema (applies_to_type/applies_to_id)
        if "applies_to_type" in df.columns and "applies_to_id" in df.columns:
            tmp = df.copy()

            # Only keep rows that apply to streams
            tmp["applies_to_type"] = tmp["applies_to_type"].astype(str).str.strip().str.lower()
            tmp = tmp[tmp["applies_to_type"] == "stream"]

            # Treat applies_to_id as stream_id
            tmp["stream_id"] = tmp["applies_to_id"].astype(str).str.strip()

            if "subject_name" not in tmp.columns:
                missing.append({"entity": "Subject", "reason": "No subject_name column", "file": p.name})
                continue

            tmp["subject_name"] = tmp["subject_name"].astype(str).str.strip()

            # Optional props
            req_level = "requirement_level" if "requirement_level" in tmp.columns else None
            min_level = "min_level" if "min_level" in tmp.columns else None
            notes = "notes" if "notes" in tmp.columns else None
            req_id = "req_id" if "req_id" in tmp.columns else None

            tmp = tmp.dropna(subset=["stream_id", "subject_name"])

            # subject nodes
            for s in tmp["subject_name"].unique():
                subj_rows.append({"subject_name": s})

            # edges Stream -> Subject with properties
            for _, r in tmp.iterrows():
                edge_rows.append({
                    "from_stream_id": r["stream_id"],
                    "to_subject_name": r["subject_name"],
                    "req_id": r[req_id] if req_id else None,
                    "requirement_level": r[req_level] if req_level else None,
                    "min_level": r[min_level] if min_level else None,
                    "notes": r[notes] if notes else None,
                    "source_file": p.name
                })

            continue  # done for this file

        # CASE 2: fallback for other schemas (old behavior)
        stream_col = first_existing_col(df, ["stream_id"]) or first_existing_col(df, ["streamid"])
        if not stream_col:
            missing.append({"entity": "Subject", "reason": "No stream_id/applies_to_id column; cannot create edges", "file": p.name})
            continue

        subj_col = first_existing_col(df, ["subject", "subject_name", "Subject", "Subject_Name"])
        if not subj_col:
            cand = [c for c in df.columns if "subject" in str(c).lower()]
            subj_col = cand[0] if cand else None

        if not subj_col:
            missing.append({"entity": "Subject", "reason": "No subject column found", "file": p.name, "cols": list(df.columns)})
            continue

        level_col = first_existing_col(df, ["level", "required_level", "min_level", "requirement_level"])
        notes_col = first_existing_col(df, ["notes", "note", "remarks", "remark", "comment"])

        tmp = df.copy()
        tmp["stream_id"] = tmp[stream_col].astype(str).str.strip()
        tmp["subject_name"] = tmp[subj_col].astype(str).str.strip()
        tmp["requirement_level"] = tmp[level_col].astype(str).str.strip() if level_col else None
        tmp["notes"] = tmp[notes_col].astype(str).str.strip() if notes_col else None
        tmp = tmp.dropna(subset=["stream_id", "subject_name"])

        for s in tmp["subject_name"].unique():
            subj_rows.append({"subject_name": s})

        for _, r in tmp.iterrows():
            edge_rows.append({
                "from_stream_id": r["stream_id"],
                "to_subject_name": r["subject_name"],
                "requirement_level": r.get("requirement_level"),
                "notes": r.get("notes"),
                "source_file": p.name
            })

    nodes_subject = pd.DataFrame(subj_rows).drop_duplicates(subset=["subject_name"])
    edges = pd.DataFrame(edge_rows).drop_duplicates()

    return nodes_subject, edges, missing

# =========================
# VALIDATION
# =========================

def validate_refs(stages, streams, careers, exams, govjobs, edges_stage_stream, edges_stage_exam, edges_stage_job, edges_stream_subject):
    report = {
        "counts": {},
        "missing": [],
        "duplicates": {},
    }
    missing_rows = []

    # counts
    report["counts"] = {
        "stages": len(stages),
        "streams": len(streams),
        "careers": len(careers),
        "exams": len(exams),
        "gov_jobs": len(govjobs),
        "edges_stage_has_stream": len(edges_stage_stream),
        "edges_stage_has_exam": len(edges_stage_exam),
        "edges_stage_has_gov_job": len(edges_stage_job),
        "edges_stream_requires_subject": len(edges_stream_subject),
    }

    # duplicates
    def dup_count(df, col):
        if df.empty or col not in df.columns:
            return 0
        return int(df[col].duplicated().sum())

    report["duplicates"] = {
        "stage_id": dup_count(stages, "stage_id"),
        "stream_id": dup_count(streams, "stream_id"),
        "career_id": dup_count(careers, "career_id"),
        "exam_id": dup_count(exams, "exam_id"),
        "job_id": dup_count(govjobs, "job_id"),
    }

    stage_set = set(stages["stage_id"].dropna().astype(str).tolist()) if not stages.empty else set()
    stream_set = set(streams["stream_id"].dropna().astype(str).tolist()) if not streams.empty else set()

    # stage refs in edges
    for df, edge_name, col in [
        (edges_stage_stream, "edges_stage_has_stream", "from_stage_id"),
        (edges_stage_exam, "edges_stage_has_exam", "from_stage_id"),
        (edges_stage_job, "edges_stage_has_gov_job", "from_stage_id"),
    ]:
        if df.empty:
            continue
        for _, r in df.iterrows():
            sid = r.get(col)
            if sid and sid not in stage_set:
                report_add(missing_rows, edge_name, "Unknown stage_id", {"stage_id": sid, "row": dict(r)})

    # stream refs in subject edges
    if not edges_stream_subject.empty:
        for _, r in edges_stream_subject.iterrows():
            stid = r.get("from_stream_id")
            if stid and stid not in stream_set:
                report_add(missing_rows, "edges_stream_requires_subject", "Unknown stream_id", {"stream_id": stid, "row": dict(r)})

    report["missing_count"] = len(missing_rows)
    return report, pd.DataFrame(missing_rows)


# =========================
# MAIN
# =========================

def main():
    # Build nodes
    stages = build_nodes_stage()
    stream_groups = build_nodes_stream_group()

    streams, edges_stage_stream, miss_stream = build_nodes_stream_and_edges_stage_has_stream()
    careers, miss_career = build_nodes_career()
    exams, edges_stage_exam, miss_exam = build_nodes_exam_and_edges_stage_has_exam()
    govjobs, edges_stage_job, miss_job = build_nodes_gov_job_and_edges_stage_has_gov_job()
    subjects, edges_stream_subject, miss_subj = build_nodes_subject_and_edges_stream_requires_subject()

    edges_stream_group, miss_sg = build_edges_stream_in_group()
    edges_career_group, miss_cg = build_edges_career_related_to_group()

    # Write nodes
    write_csv(stages, NODES_DIR / "nodes_stage.csv")
    write_csv(streams, NODES_DIR / "nodes_stream.csv")
    write_csv(subjects, NODES_DIR / "nodes_subject.csv")
    write_csv(careers, NODES_DIR / "nodes_career.csv")
    write_csv(exams, NODES_DIR / "nodes_exam.csv")
    write_csv(govjobs, NODES_DIR / "nodes_gov_job.csv")
    write_csv(stream_groups, NODES_DIR / "nodes_stream_group.csv")

    # Write edges
    write_csv(edges_stage_stream, EDGES_DIR / "edges_stage_has_stream.csv")
    write_csv(edges_stream_group, EDGES_DIR / "edges_stream_in_group.csv")
    write_csv(edges_career_group, EDGES_DIR / "edges_career_related_to_group.csv")
    write_csv(edges_stage_exam, EDGES_DIR / "edges_stage_has_exam.csv")
    write_csv(edges_stage_job, EDGES_DIR / "edges_stage_has_gov_job.csv")
    write_csv(edges_stream_subject, EDGES_DIR / "edges_stream_requires_subject.csv")

    # Validation
    report, missing_df = validate_refs(
        stages, streams, careers, exams, govjobs,
        edges_stage_stream, edges_stage_exam, edges_stage_job, edges_stream_subject
    )

    # Add build-time warnings from detectors
    build_warnings = safe_concat([
        pd.DataFrame(miss_stream),
        pd.DataFrame(miss_career),
        pd.DataFrame(miss_exam),
        pd.DataFrame(miss_job),
        pd.DataFrame(miss_subj),
        pd.DataFrame(miss_sg),
        pd.DataFrame(miss_cg),
    ])
    report["build_warnings_count"] = int(len(build_warnings))
    report["output_paths"] = {
        "nodes": str(NODES_DIR),
        "edges": str(EDGES_DIR),
        "reports": str(REPORTS_DIR),
    }

    # Write reports
    with open(REPORTS_DIR / "validation_report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    if not missing_df.empty:
        write_csv(missing_df, REPORTS_DIR / "missing_refs.csv")

    if not build_warnings.empty:
        write_csv(build_warnings, REPORTS_DIR / "build_warnings.csv")

    print("\nDONE  02_normalized generated.")
    print(f"Nodes:   {NODES_DIR}")
    print(f"Edges:   {EDGES_DIR}")
    print(f"Reports: {REPORTS_DIR}")
    print("Open validation_report.json and missing_refs.csv to see problems (if any).")

if __name__ == "__main__":
    main()