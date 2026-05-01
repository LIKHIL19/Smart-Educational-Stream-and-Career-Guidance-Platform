import json, hashlib, statistics, collections, re

PATH = "data/processed/all_books_chunks.jsonl"

PAGE_NUM_RE = re.compile(r"^\d{1,4}$")

def garbage_score(text: str) -> float:
    # Very simple: percentage of characters that are not alnum or common punctuation/space
    allowed = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 \n\t.,;:?!'\"()-/₹%&+->")
    bad = sum(1 for ch in text if ch not in allowed)
    return bad / max(1, len(text))

def main():
    chunks = []
    with open(PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                chunks.append(json.loads(line))

    print(f"\nTotal chunks: {len(chunks)}")

    # Length stats
    lens = [len(c.get("text","")) for c in chunks]
    print(f"Length min/median/mean/max: {min(lens)} / {statistics.median(lens)} / {sum(lens)/len(lens):.1f} / {max(lens)}")

    # Sections
    sec = collections.Counter(c["section"] for c in chunks)
    print("\nSection counts:")
    for k,v in sec.most_common():
        print(f"  {k:22s} {v}")

    # Duplicates by exact text hash
    hashes = collections.Counter(hashlib.md5(c["text"].encode("utf-8")).hexdigest() for c in chunks)
    dup_chunks = sum(1 for c in chunks if hashes[hashlib.md5(c["text"].encode('utf-8')).hexdigest()] > 1)
    dup_groups = sum(1 for h,cnt in hashes.items() if cnt > 1)
    extra_dupes = sum(hashes[h]-1 for h in hashes if hashes[h] > 1)

    print(f"\nDuplicate groups (same text repeated): {dup_groups}")
    print(f"Chunks involved in duplicates: {dup_chunks}")
    print(f"Extra duplicate copies: {extra_dupes}")

    # Duplicates by section
    dup_by_section = collections.Counter()
    for c in chunks:
        h = hashlib.md5(c["text"].encode("utf-8")).hexdigest()
        if hashes[h] > 1:
            dup_by_section[c["section"]] += 1
    print("\nDuplicate chunks by section:")
    for k,v in dup_by_section.most_common():
        print(f"  {k:22s} {v}")

    # Garbage detection
    scores = [garbage_score(c["text"]) for c in chunks]
    worst = sorted([(scores[i], i) for i in range(len(chunks))], reverse=True)[:10]
    print(f"\nGarbage score mean/max: {statistics.mean(scores):.4f} / {max(scores):.4f}")
    print("\nTop 10 worst chunks (likely OCR trash):")
    for s,i in worst:
        c = chunks[i]
        snippet = c["text"].replace("\n"," ")[:120]
        print(f"  score={s:.3f} | {c['doc_id']} {c['pages']} | {c['career']} | {c['section']} | {snippet}")

if __name__ == "__main__":
    main()