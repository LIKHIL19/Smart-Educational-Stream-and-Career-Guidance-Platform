import json, re, statistics, hashlib

IN_PATH = "data/processed/all_books_chunks.jsonl"
OUT_PATH = "data/processed/all_books_chunks.filtered.jsonl"
QUAR_PATH = "data/processed/all_books_chunks.quarantine.jsonl"

GARBAGE_THRESHOLD = 0.08
MAX_LEN = 2800        # optional cap
MIN_LEN = 60          # drop tiny chunks
DEDUP_SECTIONS = {"SCHOLARSHIPS", "LOANS"}  # set() to disable

def garbage_score(text: str) -> float:
    allowed = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 \n\t.,;:?!'\"()-/₹%&+->")
    bad = sum(1 for ch in text if ch not in allowed)
    return bad / max(1, len(text))

def career_is_bad(name: str) -> bool:
    n = (name or "").strip()
    if len(n) < 3:
        return True
    letters = sum(c.isalpha() for c in n)
    if letters / max(1, len(n)) < 0.4:   # mostly symbols
        return True
    return False

def main():
    kept = 0
    quarantined = 0
    seen = set()  # for dedup of certain sections

    with open(OUT_PATH, "w", encoding="utf-8") as out, open(QUAR_PATH, "w", encoding="utf-8") as q:
        with open(IN_PATH, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                c = json.loads(line)

                text = c.get("text", "")
                sec = c.get("section", "")
                career = c.get("career", "")

                # hard length rules
                if len(text) < MIN_LEN or len(text) > MAX_LEN:
                    c["_reason"] = "length_out_of_bounds"
                    q.write(json.dumps(c, ensure_ascii=False) + "\n")
                    quarantined += 1
                    continue

                # garbage filter
                gs = garbage_score(text)
                if gs > GARBAGE_THRESHOLD:
                    c["_reason"] = f"garbage_score>{GARBAGE_THRESHOLD}"
                    c["_garbage_score"] = gs
                    q.write(json.dumps(c, ensure_ascii=False) + "\n")
                    quarantined += 1
                    continue

                # bad career label filter (important)
                if career_is_bad(career):
                    c["_reason"] = "bad_career_label"
                    c["_garbage_score"] = gs
                    q.write(json.dumps(c, ensure_ascii=False) + "\n")
                    quarantined += 1
                    continue

                # optional dedup (only scholarships/loans)
                if sec in DEDUP_SECTIONS:
                    h = hashlib.md5(text.encode("utf-8")).hexdigest()
                    key = (sec, h)
                    if key in seen:
                        c["_reason"] = "dedup_section"
                        q.write(json.dumps(c, ensure_ascii=False) + "\n")
                        quarantined += 1
                        continue
                    seen.add(key)

                out.write(json.dumps(c, ensure_ascii=False) + "\n")
                kept += 1

    print(f" Kept: {kept}")
    print(f" Quarantined: {quarantined}")
    print(f"Output: {OUT_PATH}")
    print(f"Quarantine: {QUAR_PATH}")

if __name__ == "__main__":
    main()