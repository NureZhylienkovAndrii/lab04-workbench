import argparse
import time

from kb.config import load_config
from kb.embedder import GeminiEmbedder
from kb.store import KnowledgeStore


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("query")
    parser.add_argument("--k", type=int)
    parser.add_argument("--tag")
    parser.add_argument("--max-distance", type=float)
    parser.add_argument("--raw", action="store_true")

    args = parser.parse_args()

    cfg = load_config()

    k = args.k if args.k is not None else cfg.top_k

    threshold = (
        args.max_distance
        if args.max_distance is not None
        else cfg.max_distance
    )

    if k < 1:
        parser.error("--k must be positive")

    if not 0 <= threshold <= 2:
        parser.error("--max-distance must be between 0 and 2")

    store = KnowledgeStore(
        embedder=GeminiEmbedder(
            cfg.embed_model,
            cfg.embed_dim
        ),
        collection=cfg.collection,
        path=cfg.chroma_path
    )

    started = time.perf_counter()

    hits = store.search(
        args.query,
        k=k,
        tag=args.tag
    )

    elapsed = time.perf_counter() - started

    accepted = [
        hit for hit in hits
        if hit.distance <= threshold
    ]

    print("=== KNOWLEDGE SEARCH ===")
    print("Query:", args.query)
    print("Collection:", store.name)
    print("Embedder:", store.embedder.name)
    print("Top K:", k)
    print("Threshold:", threshold)
    print("Tag:", args.tag or "-")
    print("Retrieved:", len(hits))
    print("Accepted:", len(accepted))

    for rank, hit in enumerate(hits, 1):
        relevant = hit.distance <= threshold

        if not relevant and not args.raw:
            continue

        print(f"\n=== RESULT {rank} ===")
        print("Title:", hit.title)
        print("Path:", hit.path)
        print("Heading:", hit.heading)
        print("Distance:", round(hit.distance, 6))
        print("Similarity:", round(1 - hit.distance, 6))
        print("Status:", "ACCEPTED" if relevant else "REJECTED")
        print("Text:")
        print(hit.text)

    if not accepted:
        print("\nNOT_FOUND")

    print("\nEmbedding calls:", store.embedder.calls)
    print("Elapsed seconds:", round(elapsed, 3))


if __name__ == "__main__":
    main()
