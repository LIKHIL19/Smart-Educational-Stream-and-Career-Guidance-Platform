import os
import re
from pathlib import Path
import pandas as pd

# =========================
# CONFIG
# =========================

BASE_DIR = Path(r"C:\PROJECTS\MINOR PROJECT\career_guidence_code\career-kg\data\00_raw")
OUT_DIR  = Path(r"C:\PROJECTS\MINOR PROJECT\career_guidence_code\career-kg\data\01_cleaned")

# Subfolders (must match your folder names EXACTLY)
FOLDERS = {
    "careers": "careers",
    "streams": "Streams",
    "subjects": "Subjects",
    "exams": "Exams",
    "govt_jobs": "Govt Jobs",
}

OUT_DIR.mkdir(parents=True, exist_ok=True)

# Canonical stage ids (match stages_table.csv)
STAGE_CANON = {
    # streams style -> canonical
    "S1": "S10",
    "S2": "S12",
    "S2D": "DIP",
    "S1V": "ITI",
    "S3": "UG",
    "S4": "PG",
    "S5": "PHD",

    # exams style -> canonical
    "PD": "DIP",

    # already canonical
    "S10": "S10",
    "S12": "S12",
    "DIP": "DIP",
    "ITI": "ITI",
    "UG": "UG",
    "PG": "PG",
    "PHD": "PHD",
}

# Govt-jobs sometimes uses text labels
STAGE_TEXT_CANON = {
    "after 10th": "S10",
    "after 12th": "S12",
    "after ug": "UG",
    "after pg": "PG",
    "after phd": "PHD",
    "after diploma": "DIP",
    "after polytechnic diploma": "DIP",
    "polytechnic diploma": "DIP",
    "iti": "ITI",
}

# Stream group normalization (for career related_streams + stream grouping)
GROUP_ALIASES = {
    "science": "Science",
    "commerce": "Commerce",
    "arts": "Arts",
    "humanities": "Arts",
    "engineering": "Engineering/IT",
    "it": "Engineering/IT",
    "computer": "Engineering/IT",
    "computer science": "Engineering/IT",
    "cs": "Engineering/IT",
    "medical": "Medical/Health",
    "health": "Medical/Health",
    "paramedical": "Medical/Health",
    "law": "Law",
    "any": "Any",
    "all": "Any",
}
DEFAULT_GROUP = "Any"


# =========================
# HELPERS
# =========================

def drop_unnamed_cols(df: pd.DataFrame) -> pd.DataFrame:
    return df.loc[:, [c for c in df.columns if not str(c).startswith("Unnamed:")]]

def safe_strip(x):
    if pd.isna(x):
        return x
    return str(x).strip()

def normalize_stage_value(val):
    """Handles coded stage IDs + text labels."""
    if pd.isna(val):
        return None
    s = str(val).strip()
    s_low = re.sub(r"\s+", " ", s.lower().strip())

    if s in STAGE_CANON:
        return STAGE_CANON[s]
    if s_low in STAGE_TEXT_CANON:
        return STAGE_TEXT_CANON[s_low]
    return s  # keep raw if unknown

def split_multi(value):
    """Split multi-valued text like 'Science, Commerce / Any' into tokens."""
    if pd.isna(value):
        return []
    s = str(value).strip()
    if not s:
        return []
    parts = re.split(r"[,/;|]+", s)
    return [p.strip() for p in parts if p.strip()]

def normalize_group(token: str) -> str:
    t = token.strip().lower()
    if t in GROUP_ALIASES:
        return GROUP_ALIASES[t]
    for k, v in GROUP_ALIASES.items():
        if k in t:
            return v
    return DEFAULT_GROUP

def robust_read_table(path: Path) -> pd.DataFrame:
    """
    Reads CSV or Excel. Handles weird extensions like .csv.xls.
    """
    suffix = "".join(path.suffixes).lower()  # e.g., ".csv.xls"
    if suffix.endswith(".csv"):
        return pd.read_csv(path, encoding="utf-8", engine="python")
    # excel-like
    try:
        return pd.read_excel(path)
    except Exception:
        # last resort try csv
        return pd.read_csv(path, encoding="utf-8", engine="python")

def write_clean(df: pd.DataFrame, out_path: Path):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_path, index=False)

def clean_common(df: pd.DataFrame) -> pd.DataFrame:
    df = drop_unnamed_cols(df)
    df.columns = [str(c).strip() for c in df.columns]
    for c in df.columns:
        df[c] = df[c].apply(safe_strip)
    return df


# =========================
# STAGES: detect file in root of 00_raw
# =========================

def find_stages_file() -> Path:
    # Your screenshot shows stages_table (might be .csv). Earlier you had "stages _table.csv".
    # We’ll accept anything starting with "stages" in BASE_DIR.
    candidates = []
    for p in BASE_DIR.iterdir():
        if p.is_file() and p.name.lower().startswith("stages"):
            candidates.append(p)
    if not candidates:
        raise FileNotFoundError(f"No stages file found in {BASE_DIR}. Put stages_table.csv in 00_raw root.")
    # prefer .csv if multiple
    candidates.sort(key=lambda x: (not x.name.lower().endswith(".csv"), x.name.lower()))
    return candidates[0]

def clean_stages():
    stages_path = find_stages_file()
    df = robust_read_table(stages_path)
    df = clean_common(df)
    if "stage_id" in df.columns:
        df["stage_id_canonical"] = df["stage_id"].apply(normalize_stage_value)
    write_clean(df, OUT_DIR / "stages_table_CLEAN.csv")


# =========================
# STREAMS
# =========================

def infer_stage_from_filename(name: str):
    n = name.lower()
    if "10" in n: return "S10"
    if "12" in n: return "S12"
    if "diploma" in n or "polytechnic" in n: return "DIP"
    if "vocational" in n or "iti" in n: return "ITI"
    if "phd" in n: return "PHD"
    if "pg" in n: return "PG"
    if "ug" in n: return "UG"
    return None

def clean_streams():
    stream_dir = BASE_DIR / FOLDERS["streams"]
    out_stream_dir = OUT_DIR / FOLDERS["streams"]
    stream_to_group_rows = []

    for path in stream_dir.glob("*"):
        if not path.is_file():
            continue
        if not (path.suffix.lower() in [".csv", ".xls", ".xlsx"] or "".join(path.suffixes).lower().endswith(".csv.xls")):
            continue

        df = robust_read_table(path)
        df = clean_common(df)

        stage_guess = infer_stage_from_filename(path.name)

        if "stage_id" in df.columns:
            df["stage_id_canonical"] = df["stage_id"].apply(normalize_stage_value)
        elif "stage" in df.columns:
            df["stage_id_canonical"] = df["stage"].apply(normalize_stage_value)
        else:
            df["stage_id_canonical"] = stage_guess

        # stream_name column detection
        stream_name_col = next((c for c in ["stream_name", "name", "stream", "Stream", "Stream_Name"] if c in df.columns), None)
        group_col = next((c for c in ["stream_group", "group", "category", "stream_category"] if c in df.columns), None)

        if stream_name_col and "stream_id" in df.columns:
            for _, row in df.iterrows():
                sid = row.get("stream_id", None)
                if sid is None or pd.isna(sid):
                    continue
                raw_group = row.get(group_col, None) if group_col else None
                sname = row.get(stream_name_col, None)

                if raw_group and not pd.isna(raw_group):
                    group = normalize_group(str(raw_group))
                else:
                    group = normalize_group(str(sname) if sname else DEFAULT_GROUP)

                stream_to_group_rows.append({"stream_id": sid, "group_name": group})

        out_name = path.stem + "_CLEAN.csv"
        write_clean(df, out_stream_dir / out_name)

    if stream_to_group_rows:
        stg = pd.DataFrame(stream_to_group_rows).drop_duplicates()
        write_clean(stg, OUT_DIR / "stream_to_group.csv")


# =========================
# SUBJECTS
# =========================

def clean_subjects():
    subj_dir = BASE_DIR / FOLDERS["subjects"]
    out_subj_dir = OUT_DIR / FOLDERS["subjects"]

    for path in subj_dir.glob("*"):
        if not path.is_file():
            continue
        if not (path.suffix.lower() in [".csv", ".xls", ".xlsx"] or "".join(path.suffixes).lower().endswith(".csv.xls")):
            continue

        df = robust_read_table(path)
        df = clean_common(df)

        out_name = path.stem + "_CLEAN.csv"
        write_clean(df, out_subj_dir / out_name)


# =========================
# EXAMS
# =========================

def clean_exams():
    ex_dir = BASE_DIR / FOLDERS["exams"]
    out_ex_dir = OUT_DIR / FOLDERS["exams"]

    for path in ex_dir.glob("*"):
        if not path.is_file():
            continue
        if not (path.suffix.lower() in [".csv", ".xls", ".xlsx"] or "".join(path.suffixes).lower().endswith(".csv.xls")):
            continue

        df = robust_read_table(path)
        df = clean_common(df)

        stage_col = next((c for c in ["stage_id", "stage", "Stage", "after_stage", "eligibility_stage"] if c in df.columns), None)
        if stage_col:
            df["stage_id_canonical"] = df[stage_col].apply(normalize_stage_value)
        else:
            df["stage_id_canonical"] = infer_stage_from_filename(path.name)

        out_name = path.stem.replace(".csv", "") + "_CLEAN.csv"
        write_clean(df, out_ex_dir / out_name)


# =========================
# GOVT JOBS
# =========================

def clean_govt_jobs():
    g_dir = BASE_DIR / FOLDERS["govt_jobs"]
    out_g_dir = OUT_DIR / FOLDERS["govt_jobs"]

    for path in g_dir.glob("*"):
        if not path.is_file():
            continue
        if not (path.suffix.lower() in [".csv", ".xls", ".xlsx"] or "".join(path.suffixes).lower().endswith(".csv.xls")):
            continue

        df = robust_read_table(path)
        df = clean_common(df)

        stage_col = next((c for c in ["stage", "stage_id", "eligibility", "after", "qualification_level"] if c in df.columns), None)
        if stage_col:
            df["stage_id_canonical"] = df[stage_col].apply(normalize_stage_value)
        else:
            df["stage_id_canonical"] = infer_stage_from_filename(path.name)

        out_name = path.stem + "_CLEAN.csv"
        write_clean(df, out_g_dir / out_name)


# =========================
# CAREERS + career_to_group
# =========================

def clean_careers_and_make_career_to_group():
    c_dir = BASE_DIR / FOLDERS["careers"]
    out_c_dir = OUT_DIR / FOLDERS["careers"]

    career_to_group_rows = []

    for path in c_dir.glob("*"):
        if not path.is_file():
            continue
        if not (path.suffix.lower() in [".csv", ".xls", ".xlsx"] or "".join(path.suffixes).lower().endswith(".csv.xls")):
            continue

        df = robust_read_table(path)
        df = clean_common(df)

        if "related_streams" in df.columns and "career_id" in df.columns:
            for _, row in df.iterrows():
                cid = row.get("career_id", None)
                if cid is None or pd.isna(cid):
                    continue
                rel = row.get("related_streams", None)
                toks = split_multi(rel)
                if not toks:
                    toks = [DEFAULT_GROUP]
                for t in toks:
                    career_to_group_rows.append({"career_id": cid, "group_name": normalize_group(t)})

        out_name = path.stem + "_CLEAN.csv"
        write_clean(df, out_c_dir / out_name)

    if career_to_group_rows:
        ctg = pd.DataFrame(career_to_group_rows).drop_duplicates()
        write_clean(ctg, OUT_DIR / "career_to_group.csv")


# =========================
# STREAM GROUPS (union from stream_to_group + career_to_group)
# =========================

def create_stream_groups_file():
    groups = set()

    stg_path = OUT_DIR / "stream_to_group.csv"
    ctg_path = OUT_DIR / "career_to_group.csv"

    if stg_path.exists():
        stg = pd.read_csv(stg_path)
        groups.update(stg["group_name"].dropna().unique().tolist())

    if ctg_path.exists():
        ctg = pd.read_csv(ctg_path)
        groups.update(ctg["group_name"].dropna().unique().tolist())

    if not groups:
        groups = {DEFAULT_GROUP}

    df = pd.DataFrame(
        [{"group_id": f"G{idx+1:03d}", "group_name": g} for idx, g in enumerate(sorted(groups))]
    )
    write_clean(df, OUT_DIR / "stream_groups.csv")


# =========================
# MAIN
# =========================

def main():
    # sanity checks
    for k, folder in FOLDERS.items():
        p = BASE_DIR / folder
        if not p.exists():
            raise FileNotFoundError(f"Missing folder: {p} (check your folder names)")
    print("Cleaning stages...")
    clean_stages()

    print("Cleaning streams...")
    clean_streams()

    print("Cleaning subjects...")
    clean_subjects()

    print("Cleaning exams...")
    clean_exams()

    print("Cleaning government jobs...")
    clean_govt_jobs()

    print("Cleaning careers + creating career_to_group mapping...")
    clean_careers_and_make_career_to_group()

    print("Creating stream_groups.csv ...")
    create_stream_groups_file()

    print("\nDONE ")
    print(f"Cleaned output written to: {OUT_DIR}")

if __name__ == "__main__":
    main()