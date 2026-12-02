import argparse
import json

from collections import Counter

from kb.config import load_config
from kb.embedder import GeminiEmbedder
from kb.store import KnowledgeStore


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--limit",
        type=int,
        default=5
    )

    args = parser.parse_args()

    cfg = load_config()

    store = KnowledgeStore(
        embedder=GeminiEmbedder(
            cfg.embed_model,
            cfg.embed_dim
        ),
        collection=cfg.collection,
        path=cfg.chroma_path
    )

    data = store.col.get(
        include=["documents", "metadatas"]
    )

    print("=== CHROMA COLLECTION BROWSER ===")
    print("Collection:", store.name)
    print("Embedder:", store.embedder.name)
    print("Storage:", cfg.chroma_path)
    print("Records:", store.count())
    print("Indexed notes:", len(store.indexed_hashes()))

    print("\n=== COLLECTION METADATA ===")

    print(json.dumps(
        store.col.metadata,
        ensure_ascii=False,
        indent=2
    ))

    print("\n=== CHUNKS BY NOTE ===")

    counts = Counter(
        metadata["path"]
        for metadata in data["metadatas"]
    )

    for path, count in sorted(counts.items()):
        print(f"{count:>3} | {path}")

    print("\n=== RECORD PREVIEW ===")

    records = zip(
        data["ids"],
        data["documents"],
        data["metadatas"]
    )

    for i, (record_id, document, metadata) in enumerate(records, 1):
        if i > args.limit:
            break

        print(f"\nRecord {i}")
        print("ID:", record_id)
        print("Document:", document[:300])
        print("Metadata:")

        print(json.dumps(
            metadata,
            ensure_ascii=False,
            indent=2
        ))

    print("\nEmbedding calls:", store.embedder.calls)
    print("Status: OK")


if __name__ == "__main__":
    main()
