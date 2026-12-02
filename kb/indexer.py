import argparse
import time

from dataclasses import dataclass, asdict

from .config import load_config
from .vault import iter_notes
from .chunker import chunk_note
from .embedder import GeminiEmbedder
from .store import KnowledgeStore


@dataclass
class IndexStats:
    total_notes: int = 0
    added: int = 0
    updated: int = 0
    unchanged: int = 0
    deleted: int = 0
    empty: int = 0
    embedded_chunks: int = 0
    total_chunks: int = 0
    embedding_calls: int = 0
    elapsed_seconds: float = 0.0


def sync_index(
    vault_path,
    store: KnowledgeStore,
    chunk_chars: int = 1200
) -> IndexStats:
    started = time.perf_counter()
    initial_calls = store.embedder.calls

    stats = IndexStats()

    notes = {
        note.path: note
        for note in iter_notes(vault_path)
    }

    indexed = store.indexed_hashes()

    stats.total_notes = len(notes)

    for path, note in sorted(notes.items()):
        if indexed.get(path) == note.content_hash:
            stats.unchanged += 1
            print(f"[SKIP] {path}")
            continue

        chunks = chunk_note(note, chunk_chars)

        if not chunks:
            if path in indexed:
                store.delete_note(path)

            stats.empty += 1
            print(f"[EMPTY] {path}")
            continue

        store.replace_note(
            chunks,
            note.content_hash,
            note.tags
        )

        stats.embedded_chunks += len(chunks)

        if path in indexed:
            stats.updated += 1
            print(f"[UPDATE] {path}: {len(chunks)} chunks")
        else:
            stats.added += 1
            print(f"[ADD] {path}: {len(chunks)} chunks")

    for path in sorted(set(indexed) - set(notes)):
        store.delete_note(path)

        stats.deleted += 1
        print(f"[DELETE] {path}")

    stats.total_chunks = store.count()

    stats.embedding_calls = (
        store.embedder.calls - initial_calls
    )

    stats.elapsed_seconds = round(
        time.perf_counter() - started, 3
    )

    return stats


def main():
    parser = argparse.ArgumentParser(
        description="Incremental Obsidian knowledge index"
    )

    parser.add_argument(
        "--rebuild",
        action="store_true"
    )

    args = parser.parse_args()
    cfg = load_config()

    embedder = GeminiEmbedder(
        model=cfg.embed_model,
        dim=cfg.embed_dim
    )

    store = KnowledgeStore(
        embedder=embedder,
        collection=cfg.collection,
        path=cfg.chroma_path
    )

    if args.rebuild:
        store.reset()

    print("=== KNOWLEDGE BASE INDEXER ===")
    print("Vault:", cfg.vault_path)
    print("Chroma:", cfg.chroma_path)
    print("Collection:", cfg.collection)
    print("Embedder:", embedder.name)
    print("Chunk size:", cfg.chunk_chars)
    print()

    stats = sync_index(
        cfg.vault_path,
        store,
        cfg.chunk_chars
    )

    print("\n=== INDEXING SUMMARY ===")

    for key, value in asdict(stats).items():
        print(f"{key}: {value}")

    print("Status: OK")


if __name__ == "__main__":
    main()
