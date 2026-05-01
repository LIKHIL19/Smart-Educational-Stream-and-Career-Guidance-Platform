import os
import json
from tqdm import tqdm

INPUT_DIR = "data/processed/cleaned_pages_final"
OUTPUT_DIR = "data/processed/cards"
DOC_ID = "v1_part9"

def ensure_dir(path):
    os.makedirs(path, exist_ok=True)

def load_pages(input_dir):
    files = sorted([f for f in os.listdir(input_dir) if f.endswith(".json")])
    pages = []
    for f in files:
        with open(os.path.join(input_dir, f), "r", encoding="utf-8") as fh:
            pages.append(json.load(fh))
    return pages

def guess_title(text):
    # first non-empty line is usually the career title
    for line in text.splitlines():
        line = line.strip()
        if line and len(line) <= 50:
            return line
    return None

def segment_two_page_cards(pages):
    cards = []
    i = 0
    card_no = 1

    while i < len(pages):
        p1 = pages[i]
        p2 = pages[i+1] if i+1 < len(pages) else None

        text1 = p1.get("clean_text", "")
        text2 = p2.get("clean_text", "") if p2 else ""

        card_text = (text1 + "\n\n" + text2).strip()

        title = guess_title(text1) or f"UNKNOWN_{card_no}"

        cards.append({
            "doc_id": DOC_ID,
            "card_id": f"{DOC_ID}_card_{str(card_no).zfill(4)}",
            "career_title": title,
            "pages": [p1["page_number"]] + ([p2["page_number"]] if p2 else []),
            "full_text": card_text
        })

        card_no += 1
        i += 2

    return cards

def main():
    ensure_dir(OUTPUT_DIR)
    pages = load_pages(INPUT_DIR)

    cards = segment_two_page_cards(pages)

    for card in tqdm(cards):
        out_path = os.path.join(OUTPUT_DIR, f"{card['card_id']}.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(card, f, indent=2, ensure_ascii=False)

    print(f" Created {len(cards)} cards in {OUTPUT_DIR}")

if __name__ == "__main__":
    main()