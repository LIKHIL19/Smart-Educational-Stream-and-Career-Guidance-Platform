import os
import json
import re
from tqdm import tqdm

CARDS_DIR = "data/processed/cards"
OUT_JSONL = "data/processed/rag_chunks.jsonl"

# canonical section names + patterns (we accept OCR-damaged variants)
SECTION_PATTERNS = [
    ("DESCRIPTION", re.compile(r"^(?!PERSONALITY TRAITS|SCHOLARSHIPS|LOANS|COURSE FEE|WHERE WILL YOU WORK\?|WHERE WILL YOU STUDY\?|EXPECTED GROWTH PATH|EXAMPLE FROM THE FIELD).+$")),
    ("PERSONALITY TRAITS", re.compile(r"^PERSONALITY TRAITS$")),
    ("SCHOLARSHIPS", re.compile(r"^SCHOLARSHIPS$")),
    ("LOANS", re.compile(r"^LOANS$")),
    ("COURSE FEE", re.compile(r".*COURSE FEE$")),  # handles "J COURSE FEE", "~ COURSE FEE"
    ("EDUCATIONAL PATHWAY", re.compile(r".*PATHWAY$")),  # sometimes OCR mangles header
    ("EXPECTED INCOME", re.compile(r".*EXPECTED INCOME$|.*figures.*indicative.*", re.IGNORECASE)),
    ("WHERE WILL YOU WORK?", re.compile(r"^WHERE WILL YOU WORK\?$")),
    ("WHERE WILL YOU STUDY?", re.compile(r"^WHERE WILL YOU STUDY\?$")),
    ("EXPECTED GROWTH PATH", re.compile(r"^EXPECTED GROWTH PATH$")),
    ("EXAMPLE FROM THE FIELD", re.compile(r"^EXAMPLE FROM THE FIELD.*$")),
]

PAGE_NUM_RE = re.compile(r"^\d{1,4}$")
FOOTER_RE = re.compile(r"^Opportunities for work exist.*$", re.IGNORECASE)

def clean_lines(lines):
    out = []
    for ln in lines:
        ln = ln.strip()
        if not ln:
            continue
        if PAGE_NUM_RE.match(ln):
            continue
        if FOOTER_RE.match(ln):
            continue
        # remove weird OCR garbage-only lines
        if len(ln) <= 3 and not any(c.isalnum() for c in ln):
            continue
        out.append(ln)
    return out

def split_into_sections(card_text):
    lines = clean_lines(card_text.splitlines())

    # Find section boundaries
    sections = []
    current_section = "DESCRIPTION"
    buffer = []

    def flush():
        nonlocal buffer
        if buffer:
            sections.append((current_section, "\n".join(buffer).strip()))
            buffer = []

    for ln in lines:
        # detect a new section header
        new_section = None
        for name, pat in SECTION_PATTERNS[1:]:  # skip DESCRIPTION pseudo
            if pat.match(ln):
                new_section = name
                break

        if new_section:
            flush()
            current_section = new_section
            continue

        buffer.append(ln)

    flush()
    return sections

def load_cards(cards_dir):
    files = sorted([f for f in os.listdir(cards_dir) if f.endswith(".json")])
    for f in files:
        with open(os.path.join(cards_dir, f), "r", encoding="utf-8") as fh:
            yield json.load(fh)

def main():
    # overwrite output
    if os.path.exists(OUT_JSONL):
        os.remove(OUT_JSONL)

    total_chunks = 0

    with open(OUT_JSONL, "w", encoding="utf-8") as out:
        for card in tqdm(list(load_cards(CARDS_DIR))):
            career = card.get("career_title", "UNKNOWN").strip()
            pages = card.get("pages", [])
            doc_id = card.get("doc_id", "unknown")
            card_id = card.get("card_id", "unknown")
            text = card.get("full_text", "")

            sections = split_into_sections(text)

            # create chunk per section
            for section, sec_text in sections:
                if not sec_text or len(sec_text) < 40:
                    continue

                chunk = {
                    "chunk_id": f"{card_id}_{section.lower().replace(' ', '_').replace('?', '')}",
                    "doc_id": doc_id,
                    "card_id": card_id,
                    "career": career,
                    "section": section,
                    "pages": pages,
                    "text": sec_text
                }
                out.write(json.dumps(chunk, ensure_ascii=False) + "\n")
                total_chunks += 1

    print(f" Done. Wrote {total_chunks} chunks to {OUT_JSONL}")

if __name__ == "__main__":
    main()