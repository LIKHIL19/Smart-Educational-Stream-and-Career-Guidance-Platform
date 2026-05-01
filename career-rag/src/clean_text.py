import os
import json
import re
from tqdm import tqdm

INPUT_DIR = "data/processed/cleaned_pages"
OUTPUT_DIR = "data/processed/cleaned_pages_final"

PAGE_NUM_RE = re.compile(r"^\s*\d{1,4}\s*$")

# common OCR junk at start of headings like "~J COURSE FEE"
LEADING_GARBAGE_RE = re.compile(r"^[^A-Za-z0-9]+(?=[A-Z])")

# remove standalone bullet junk like "• .."
BULLET_JUNK_RE = re.compile(r"^\s*•\s*\.\.\s*$")

# collapse excessive spaces
MULTISPACE_RE = re.compile(r"[ \t]+")

def ensure_dir(path: str):
    os.makedirs(path, exist_ok=True)

def clean_lines(text: str) -> str:
    lines = text.splitlines()
    cleaned = []

    for line in lines:
        raw = line.rstrip()

        # skip page numbers
        if PAGE_NUM_RE.match(raw):
            continue

        # skip empty
        if not raw.strip():
            continue

        # remove bullet junk line
        if BULLET_JUNK_RE.match(raw):
            continue

        # remove weird leading garbage on lines (e.g., "~J COURSE FEE")
        raw = LEADING_GARBAGE_RE.sub("", raw).strip()

        # normalize whitespace
        raw = MULTISPACE_RE.sub(" ", raw).strip()

        cleaned.append(raw)

    # join back with newline
    return "\n".join(cleaned)

def main():
    ensure_dir(OUTPUT_DIR)
    files = sorted([f for f in os.listdir(INPUT_DIR) if f.endswith(".json")])

    for fname in tqdm(files):
        in_path = os.path.join(INPUT_DIR, fname)
        out_path = os.path.join(OUTPUT_DIR, fname)

        with open(in_path, "r", encoding="utf-8") as f:
            page = json.load(f)

        text = page.get("ordered_text", "")
        cleaned_text = clean_lines(text)

        out = {
            "doc_id": page.get("doc_id"),
            "page_number": page.get("page_number"),
            "clean_text": cleaned_text
        }

        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=2, ensure_ascii=False)

    print(" Cleaning complete. Output in:", OUTPUT_DIR)

if __name__ == "__main__":
    main()