import os
import json
import argparse
from typing import List, Dict, Iterable, Generator, Tuple

import chromadb
from chromadb.config import Settings
from tqdm import tqdm

from sentence_transformers import SentenceTransformer


def batched(items: List, batch_size: int) -> Generator[List, None, None]:
    """Yield lists of size batch_size."""
    for i in range(0, len(items), batch_size):
        yield items[i:i + batch_size]


def load_jsonl(path: str) -> List[Dict]:
    """Load a JSONL file into a list of dicts."""
    data: List[Dict] = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            data.append(json.loads(line))
    return data


def make_unique_ids(base_ids: List[str]) -> List[str]:
    """
    Make IDs unique by appending __dupN when duplicates occur.
    This preserves the original ID and prevents Chroma DuplicateIDError.
    """
    seen = {}
    out = []
    for bid in base_ids:
        if bid not in seen:
            seen[bid] = 1
            out.append(bid)
        else:
            seen[bid] += 1
            out.append(f"{bid}__dup{seen[bid]}")
    return out


def main():
    parser = argparse.ArgumentParser(description="Index book RAG chunks into ChromaDB (persistent).")
    parser.add_argument("--infile", default="data/processed/all_books_chunks.filtered.jsonl")
    parser.add_argument("--persist_dir", default="data/chroma/books")
    parser.add_argument("--collection", default="books_rag")
    parser.add_argument("--model", default="all-MiniLM-L6-v2")
    parser.add_argument("--batch_size", type=int, default=64)
    parser.add_argument("--n_results", type=int, default=5)
    args = parser.parse_args()

    infile = args.infile
    persist_dir = args.persist_dir
    collection_name = args.collection

    if not os.path.exists(infile):
        raise FileNotFoundError(f"Input file not found: {infile}")

    os.makedirs(persist_dir, exist_ok=True)

    print(f" Loading JSONL: {infile}")
    rows = load_jsonl(infile)
    print(f" Loaded {len(rows)} chunks")

    print(f" Loading embedding model: {args.model}")
    embedder = SentenceTransformer(args.model)

    print(f" Initializing Chroma persistent DB: {persist_dir}")
    client = chromadb.PersistentClient(
        path=persist_dir,
        settings=Settings(anonymized_telemetry=False)
    )

    # Rebuild cleanly each run (prevents duplicates across runs)
    try:
        client.delete_collection(collection_name)
        print(f" Deleted existing collection: {collection_name}")
    except Exception:
        pass

    col = client.get_or_create_collection(name=collection_name)

    # ---- Build documents + metadata ----
    base_ids: List[str] = []
    docs: List[str] = []
    metas: List[Dict] = []

    for r in rows:
        text = (r.get("text") or "").strip()
        if not text:
            continue

        chunk_id = (r.get("chunk_id") or "").strip()
        if not chunk_id:
            # fallback stable ID if chunk_id missing
            chunk_id = f"{r.get('doc_id','doc')}_{r.get('card_id','card')}_{r.get('section','sec')}_{r.get('pages','p')}"

        base_ids.append(chunk_id)
        docs.append(text)

        metas.append({
            "doc_id": r.get("doc_id"),
            "volume": r.get("volume"),
            "card_id": r.get("card_id"),
            "career": r.get("career"),
            "section": r.get("section"),
            "pages": str(r.get("pages")),
        })

    # Ensure unique IDs for Chroma
    ids = make_unique_ids(base_ids)

    # Basic sanity checks
    if len(ids) != len(docs) or len(docs) != len(metas):
        raise RuntimeError("Internal error: ids/docs/metas lengths do not match.")

    print(f" Prepared {len(docs)} documents for indexing")
    dup_count = len(ids) - len(set(ids))
    if dup_count > 0:
        # Should be zero after make_unique_ids
        print(f" Warning: still found {dup_count} duplicate IDs after uniquifying (unexpected).")

    # ---- Index in batches ----
    total_batches = (len(docs) + args.batch_size - 1) // args.batch_size

    for b in tqdm(range(total_batches), desc=" Indexing"):
        start = b * args.batch_size
        end = min(start + args.batch_size, len(docs))

        batch_docs = docs[start:end]
        batch_ids = ids[start:end]
        batch_metas = metas[start:end]

        embs = embedder.encode(batch_docs, show_progress_bar=False).tolist()

        col.add(
            ids=batch_ids,
            documents=batch_docs,
            metadatas=batch_metas,
            embeddings=embs
        )

    print("  Indexing complete.")

    # ---- Smoke test query ----
    q = "How to become a nurse after 12th? course fee and income"
    q_emb = embedder.encode([q]).tolist()
    res = col.query(query_embeddings=q_emb, n_results=args.n_results)

    print("\n Smoke test query:")
    print("Query:", q)

    # Defensive printing (Chroma returns lists-of-lists)
    ids_out = res.get("ids", [[]])[0]
    metas_out = res.get("metadatas", [[]])[0]
    docs_out = res.get("documents", [[]])[0]

    for i in range(min(len(ids_out), args.n_results)):
        print(f"\nResult {i+1}")
        print("ID:", ids_out[i])
        print("Meta:", metas_out[i])
        print("Text:", (docs_out[i] or "")[:300], "...")


if __name__ == "__main__":
    main()