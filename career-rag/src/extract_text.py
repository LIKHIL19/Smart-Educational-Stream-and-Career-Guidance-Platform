import os
import json
import pymupdf as fitz
from tqdm import tqdm

# ========= CONFIG =========
INPUT_PDF_PATH = "data/raw_pdfs/volume1/Exploring_Career_Cards_Volume1-part-9-ocr.pdf"
OUTPUT_DIR = "data/processed/extracted_pages"
DOC_ID = "v1_part9"
# ===========================


def ensure_dir(path):
    if not os.path.exists(path):
        os.makedirs(path)


def extract_pdf_blocks(pdf_path, output_dir, doc_id):
    ensure_dir(output_dir)

    doc = fitz.open(pdf_path)

    print(f" Processing PDF: {pdf_path}")
    print(f" Total pages: {len(doc)}")

    for page_number in tqdm(range(len(doc))):
        page = doc[page_number]

        # Extract text blocks
        blocks = page.get_text("blocks")

        page_data = {
            "doc_id": doc_id,
            "page_number": page_number + 1,
            "blocks": []
        }

        for block in blocks:
            x0, y0, x1, y1, text, block_no, block_type = block

            if not text.strip():
                continue

            page_data["blocks"].append({
                "x0": x0,
                "y0": y0,
                "x1": x1,
                "y1": y1,
                "text": text.strip()
            })

        output_file = os.path.join(
            output_dir,
            f"{doc_id}_page_{str(page_number+1).zfill(4)}.json"
        )

        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(page_data, f, indent=2, ensure_ascii=False)

    print(" Extraction complete.")


if __name__ == "__main__":
    extract_pdf_blocks(INPUT_PDF_PATH, OUTPUT_DIR, DOC_ID)