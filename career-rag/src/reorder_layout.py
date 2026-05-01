import os
import json
import re
from tqdm import tqdm

INPUT_DIR = "data/processed/extracted_pages"
OUTPUT_DIR = "data/processed/cleaned_pages"

# Heuristics tuned for your layout
TOP_BAND_Y = 140          # title/description live above this
MIN_TEXT_LEN = 3          # ignore tiny junk
PAGE_NUM_RE = re.compile(r"^\d{1,4}$")  # "377" etc.

def ensure_dir(path: str):
    os.makedirs(path, exist_ok=True)

def is_junk_text(t: str) -> bool:
    t = t.strip()
    if len(t) < MIN_TEXT_LEN:
        return True
    if PAGE_NUM_RE.match(t):
        return True
    return False

def reorder_one_page(page_data: dict) -> dict:
    blocks = [b for b in page_data["blocks"] if not is_junk_text(b["text"])]

    if not blocks:
        return {
            "doc_id": page_data["doc_id"],
            "page_number": page_data["page_number"],
            "ordered_text": ""
        }

    # Compute page width from blocks
    min_x0 = min(b["x0"] for b in blocks)
    max_x1 = max(b["x1"] for b in blocks)
    page_mid_x = (min_x0 + max_x1) / 2.0

    # 1) Top band (usually title + description)
    top_blocks = [b for b in blocks if b["y0"] < TOP_BAND_Y]
    rest_blocks = [b for b in blocks if b["y0"] >= TOP_BAND_Y]

    # Sort top band simply by y then x
    top_blocks = sorted(top_blocks, key=lambda b: (round(b["y0"], 1), round(b["x0"], 1)))

    # 2) Split into left vs right columns by x0 relative to mid
    left_blocks = [b for b in rest_blocks if b["x0"] < page_mid_x]
    right_blocks = [b for b in rest_blocks if b["x0"] >= page_mid_x]

    # Sort each column top-to-bottom
    left_blocks = sorted(left_blocks, key=lambda b: (round(b["y0"], 1), round(b["x0"], 1)))
    right_blocks = sorted(right_blocks, key=lambda b: (round(b["y0"], 1), round(b["x0"], 1)))

    # Build ordered text: top → left column → right column
    ordered_parts = []
    for group in (top_blocks, left_blocks, right_blocks):
        for b in group:
            ordered_parts.append(b["text"].strip())

    ordered_text = "\n".join(ordered_parts)

    return {
        "doc_id": page_data["doc_id"],
        "page_number": page_data["page_number"],
        "ordered_text": ordered_text
    }

def main():
    ensure_dir(OUTPUT_DIR)
    files = sorted([f for f in os.listdir(INPUT_DIR) if f.endswith(".json")])

    for fname in tqdm(files):
        in_path = os.path.join(INPUT_DIR, fname)
        out_path = os.path.join(OUTPUT_DIR, fname)

        with open(in_path, "r", encoding="utf-8") as f:
            page_data = json.load(f)

        out = reorder_one_page(page_data)

        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=2, ensure_ascii=False)

    print(" Column-aware layout reordering complete.")

if __name__ == "__main__":
    main()