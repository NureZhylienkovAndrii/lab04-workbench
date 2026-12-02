import time
from html import escape

from kb.config import load_config
from kb.embedder import GeminiEmbedder
from kb.store import KnowledgeStore
from kb.tools import make_citation


def build_store():
    cfg = load_config()

    if not (cfg.chroma_path / "chroma.sqlite3").is_file():
        raise FileNotFoundError("Chroma index not found")

    store = KnowledgeStore(
        embedder=GeminiEmbedder(
            model=cfg.embed_model,
            dim=cfg.embed_dim,
        ),
        collection=cfg.collection,
        path=cfg.chroma_path,
    )

    return store, cfg


def retrieve(
    query: str,
    store=None,
    top_k: int | None = None,
    max_distance: float | None = None,
) -> dict:
    started = time.perf_counter()

    result = {
        "kb_context": "",
        "kb_sources": [],
        "kb_status": "not_found",
        "kb_error": "",
        "kb_seconds": 0.0,
        "embedding_calls": 0,
    }

    before = 0

    try:
        if store is None:
            store, cfg = build_store()

            if top_k is None:
                top_k = cfg.top_k

            if max_distance is None:
                max_distance = cfg.max_distance

        top_k = 4 if top_k is None else top_k
        max_distance = 0.30 if max_distance is None else max_distance

        if not query.strip():
            raise ValueError("Empty query")

        if not 1 <= top_k <= 10:
            raise ValueError("Invalid top_k")

        if not 0 <= max_distance <= 2:
            raise ValueError("Invalid distance threshold")

        before = store.embedder.calls

        hits = store.search(query.strip(), k=top_k)

        accepted = [
            hit for hit in hits
            if hit.distance <= max_distance
        ]

        fragments = []

        for hit in accepted:
            citation = make_citation(
                hit.title,
                hit.heading,
            )

            result["kb_sources"].append({
                "path": hit.path,
                "title": hit.title,
                "heading": hit.heading,
                "citation": citation,
                "distance": round(hit.distance, 6),
            })

            fragments.append(
                f'<fragment path="{escape(hit.path)}">\n'
                f"Джерело: {escape(citation)}\n"
                f"Назва: {escape(hit.title)}\n"
                f"Розділ: {escape(hit.heading)}\n\n"
                f"{escape(hit.text, quote=False)}\n"
                "</fragment>"
            )

        if fragments:
            result["kb_status"] = "found"
            result["kb_context"] = "\n\n".join(fragments)

    except Exception as error:
        result["kb_status"] = "error"
        result["kb_error"] = type(error).__name__
        result["kb_context"] = ""
        result["kb_sources"] = []

    finally:
        if store is not None:
            result["embedding_calls"] = max(
                0, store.embedder.calls - before
            )

        result["kb_seconds"] = round(
            time.perf_counter() - started, 3
        )

    return result
