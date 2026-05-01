import os
import json
import re
import fitz
import yaml
from tqdm import tqdm

# Helpers
def ensure_dir(path: str):
    os.makedirs(path, exist_ok=True)

def read_yaml(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

# Step 1: Extract blocks
def extract_blocks(pdf_path: str, out_dir: str, doc_id: str):
    ensure_dir(out_dir)
    doc = fitz.open(pdf_path)

    for page_idx in tqdm(range(len(doc)), desc=f"[{doc_id}] extract"):
        page = doc[page_idx]
        blocks = page.get_text("blocks")

        page_data = {"doc_id": doc_id, "page_number": page_idx + 1, "blocks": []}
        for b in blocks:
            x0, y0, x1, y1, text, block_no, block_type = b
            if not text or not text.strip():
                continue
            page_data["blocks"].append({
                "x0": float(x0), "y0": float(y0),
                "x1": float(x1), "y1": float(y1),
                "text": text.strip()
            })

        out_path = os.path.join(out_dir, f"{doc_id}_page_{str(page_idx+1).zfill(4)}.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(page_data, f, ensure_ascii=False, indent=2)

# -------------------------
# Step 2: Column-aware reorder
# -------------------------
PAGE_NUM_RE = re.compile(r"^\s*\d{1,4}\s*$")

def is_junk_line(text: str) -> bool:
    t = text.strip()
    return (not t) or bool(PAGE_NUM_RE.match(t))

def reorder_pages(extracted_dir: str, out_dir: str, doc_id: str, top_band_y: int):
    ensure_dir(out_dir)
    files = sorted([f for f in os.listdir(extracted_dir) if f.endswith(".json")])

    for fname in tqdm(files, desc=f"[{doc_id}] reorder"):
        with open(os.path.join(extracted_dir, fname), "r", encoding="utf-8") as f:
            page = json.load(f)

        blocks = [b for b in page["blocks"] if not is_junk_line(b["text"])]

        if not blocks:
            ordered_text = ""
        else:
            min_x0 = min(b["x0"] for b in blocks)
            max_x1 = max(b["x1"] for b in blocks)
            mid_x = (min_x0 + max_x1) / 2.0

            top = [b for b in blocks if b["y0"] < top_band_y]
            rest = [b for b in blocks if b["y0"] >= top_band_y]

            top = sorted(top, key=lambda b: (round(b["y0"], 1), round(b["x0"], 1)))
            left = sorted([b for b in rest if b["x0"] < mid_x], key=lambda b: (round(b["y0"], 1), round(b["x0"], 1)))
            right = sorted([b for b in rest if b["x0"] >= mid_x], key=lambda b: (round(b["y0"], 1), round(b["x0"], 1)))

            ordered_text = "\n".join([b["text"] for b in (top + left + right)])

        out = {"doc_id": page["doc_id"], "page_number": page["page_number"], "ordered_text": ordered_text}
        with open(os.path.join(out_dir, fname), "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)

# -------------------------
# Step 3: Clean text
# -------------------------
LEADING_GARBAGE_RE = re.compile(r"^[^A-Za-z0-9]+(?=[A-Z])")
BULLET_JUNK_RE = re.compile(r"^\s*•\s*\.\.\s*$")
MULTISPACE_RE = re.compile(r"[ \t]+")
FOOTER_RE = re.compile(r"^Opportunities for work exist.*$", re.IGNORECASE)

def clean_ordered_text(reordered_dir: str, out_dir: str, doc_id: str):
    ensure_dir(out_dir)
    files = sorted([f for f in os.listdir(reordered_dir) if f.endswith(".json")])

    for fname in tqdm(files, desc=f"[{doc_id}] clean"):
        with open(os.path.join(reordered_dir, fname), "r", encoding="utf-8") as f:
            page = json.load(f)

        lines = page.get("ordered_text", "").splitlines()
        cleaned = []

        for line in lines:
            raw = line.strip()
            if not raw:
                continue
            if PAGE_NUM_RE.match(raw):
                continue
            if FOOTER_RE.match(raw):
                continue
            if BULLET_JUNK_RE.match(raw):
                continue

            raw = LEADING_GARBAGE_RE.sub("", raw).strip()
            raw = MULTISPACE_RE.sub(" ", raw).strip()
            cleaned.append(raw)

        out = {"doc_id": page["doc_id"], "page_number": page["page_number"], "clean_text": "\n".join(cleaned)}
        with open(os.path.join(out_dir, fname), "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)

# -------------------------
# Step 4: Segment into cards (default 2 pages)
# -------------------------
def load_clean_pages(clean_dir: str):
    files = sorted([f for f in os.listdir(clean_dir) if f.endswith(".json")])
    pages = []
    for fname in files:
        with open(os.path.join(clean_dir, fname), "r", encoding="utf-8") as f:
            pages.append(json.load(f))
    return pages

def guess_title(text: str):
    for line in text.splitlines():
        line = line.strip()
        if line and len(line) <= 60:
            return line
    return None

def segment_cards(clean_dir: str, out_dir: str, doc_id: str, pages_per_card: int):
    ensure_dir(out_dir)
    pages = load_clean_pages(clean_dir)

    card_no = 1
    i = 0
    while i < len(pages):
        group = pages[i:i+pages_per_card]
        if not group:
            break

        full_text = "\n\n".join(p.get("clean_text", "") for p in group).strip()
        title = guess_title(group[0].get("clean_text", "")) or f"UNKNOWN_{card_no}"

        card = {
            "doc_id": doc_id,
            "card_id": f"{doc_id}_card_{str(card_no).zfill(4)}",
            "career_title": title,
            "pages": [p["page_number"] for p in group],
            "full_text": full_text
        }

        out_path = os.path.join(out_dir, f"{card['card_id']}.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(card, f, ensure_ascii=False, indent=2)

        card_no += 1
        i += pages_per_card

# -------------------------
# Step 5: Build RAG chunks JSONL
# -------------------------
SECTION_PATTERNS = [
    ("PERSONALITY TRAITS", re.compile(r"^PERSONALITY TRAITS$", re.IGNORECASE)),
    ("SCHOLARSHIPS", re.compile(r"^SCHOLARSHIPS$", re.IGNORECASE)),
    ("LOANS", re.compile(r"^LOANS$", re.IGNORECASE)),
    ("COURSE FEE", re.compile(r".*COURSE FEE$", re.IGNORECASE)),
    ("WHERE WILL YOU WORK?", re.compile(r"^WHERE WILL YOU WORK\?$", re.IGNORECASE)),
    ("WHERE WILL YOU STUDY?", re.compile(r"^WHERE WILL YOU STUDY\?$", re.IGNORECASE)),
    ("EXPECTED GROWTH PATH", re.compile(r"^EXPECTED GROWTH PATH$", re.IGNORECASE)),
    ("EXAMPLE FROM THE FIELD", re.compile(r"^EXAMPLE FROM THE FIELD.*$", re.IGNORECASE)),
]

def split_sections(text: str):
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    sections = []
    cur = "DESCRIPTION"
    buf = []

    def flush():
        nonlocal buf
        if buf:
            sections.append((cur, "\n".join(buf).strip()))
            buf = []

    for ln in lines:
        new_sec = None
        for name, pat in SECTION_PATTERNS:
            if pat.match(ln):
                new_sec = name
                break
        if new_sec:
            flush()
            cur = new_sec
            continue
        buf.append(ln)

    flush()
    return sections

def build_chunks(cards_dir: str, out_jsonl: str, doc_id: str, volume: int, min_chars: int):
    ensure_dir(os.path.dirname(out_jsonl))
    files = sorted([f for f in os.listdir(cards_dir) if f.endswith(".json")])

    chunks_written = 0
    with open(out_jsonl, "w", encoding="utf-8") as out:
        for fname in tqdm(files, desc=f"[{doc_id}] chunks"):
            with open(os.path.join(cards_dir, fname), "r", encoding="utf-8") as f:
                card = json.load(f)

            career = card.get("career_title", "UNKNOWN").strip()
            pages = card.get("pages", [])

            for section, sec_text in split_sections(card.get("full_text", "")):
                if not sec_text or len(sec_text) < min_chars:
                    continue

                chunk = {
                    "chunk_id": f"{card['card_id']}_{section.lower().replace(' ', '_').replace('?', '')}",
                    "doc_id": doc_id,
                    "volume": volume,
                    "card_id": card["card_id"],
                    "career": career,
                    "section": section,
                    "pages": pages,
                    "text": sec_text
                }
                out.write(json.dumps(chunk, ensure_ascii=False) + "\n")
                chunks_written += 1

    return chunks_written

# -------------------------
# Runner
# -------------------------
def main():
    cfg = read_yaml("configs/config.yaml")
    out_root = cfg["output_root"]
    top_band_y = cfg["pipeline"]["top_band_y"]
    min_chars = cfg["pipeline"]["min_chunk_chars"]
    pages_per_card = cfg["pipeline"]["pages_per_card"]

    master_jsonl = os.path.join(out_root, "all_books_chunks.jsonl")
    if os.path.exists(master_jsonl):
        os.remove(master_jsonl)

    total = 0
    for book in cfg["books"]:
        doc_id = book["doc_id"]
        volume = int(book["volume"])
        pdf_path = book["pdf_path"]

        doc_out = os.path.join(out_root, doc_id)
        extracted_dir = os.path.join(doc_out, "extracted_pages")
        reordered_dir = os.path.join(doc_out, "reordered_pages")
        cleaned_dir = os.path.join(doc_out, "cleaned_pages_final")
        cards_dir = os.path.join(doc_out, "cards")
        chunks_jsonl = os.path.join(doc_out, "rag_chunks.jsonl")

        print(f"\n=== Processing {doc_id} ({pdf_path}) ===")

        extract_blocks(pdf_path, extracted_dir, doc_id)
        reorder_pages(extracted_dir, reordered_dir, doc_id, top_band_y)
        clean_ordered_text(reordered_dir, cleaned_dir, doc_id)
        segment_cards(cleaned_dir, cards_dir, doc_id, pages_per_card)

        n = build_chunks(cards_dir, chunks_jsonl, doc_id, volume, min_chars)
        print(f" {doc_id}: wrote {n} chunks")

        # append to master
        with open(master_jsonl, "a", encoding="utf-8") as m, open(chunks_jsonl, "r", encoding="utf-8") as c:
            for line in c:
                m.write(line)

        total += n

    print(f"\n Done. Master dataset: {master_jsonl}")
    print(f"Total chunks: {total}")

if __name__ == "__main__":
    main()