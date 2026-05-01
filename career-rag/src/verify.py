import os
import json
import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer

PERSIST_DIR = "data/chroma/books"
COLLECTION = "books_rag"
OUTFILE = "data/processed/verify_results.json"


def main():
    print("=== VERIFY CHROMA BOOKS DB ===")
    print("Persist dir:", os.path.abspath(PERSIST_DIR))
    print("Collection :", COLLECTION)

    if not os.path.exists(PERSIST_DIR):
        raise FileNotFoundError(f"Chroma persist dir not found: {PERSIST_DIR}")

    client = chromadb.PersistentClient(
        path=PERSIST_DIR,
        settings=Settings(anonymized_telemetry=False)
    )

    # Fail loudly if collection name is wrong
    col = client.get_collection(COLLECTION)
    count = col.count()
    print("Total records:", count)

    model = SentenceTransformer("all-MiniLM-L6-v2")

    #   3 questions (as you asked)
    queries = [
        "How to become a nurse after 12th? course fee and income",
        "Scholarships or loans for engineering after 12th",
        "Expected income/salary for software engineer and education pathway",
    ]

    dump = {
        "persist_dir": os.path.abspath(PERSIST_DIR),
        "collection": COLLECTION,
        "count": count,
        "model": "all-MiniLM-L6-v2",
        "queries": []
    }

    for qi, q in enumerate(queries, start=1):
        print("\n" + "=" * 90)
        print(f"Q{qi}: {q}")

        q_emb = model.encode([q]).tolist()
        res = col.query(query_embeddings=q_emb, n_results=3)

        ids = res.get("ids", [[]])[0]
        metas = res.get("metadatas", [[]])[0]
        docs = res.get("documents", [[]])[0]

        q_out = {"query": q, "results": []}

        for i in range(len(ids)):
            text = (docs[i] or "").replace("\n", " ").strip()
            preview = text[:280] + ("..." if len(text) > 280 else "")

            print(f"\nResult {i+1}")
            print("ID  :", ids[i])
            print("Meta:", metas[i])
            print("Text:", preview)

            q_out["results"].append({
                "rank": i + 1,
                "id": ids[i],
                "metadata": metas[i],
                "text_preview": (docs[i] or "")[:800]
            })

        dump["queries"].append(q_out)

    os.makedirs(os.path.dirname(OUTFILE), exist_ok=True)
    with open(OUTFILE, "w", encoding="utf-8") as f:
        json.dump(dump, f, ensure_ascii=False, indent=2)

    print("\n Saved full results to:", OUTFILE)


if __name__ == "__main__":
    main()