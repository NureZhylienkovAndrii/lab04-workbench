import chromadb
import pytest

from kb.chunker import chunk_note
from kb.embedder import HashEmbedder
from kb.store import KnowledgeStore, EmbedderMismatch
from kb.vault import Note


@pytest.fixture
def store(tmp_path):
    client = chromadb.PersistentClient(
        path=str(tmp_path / "chroma")
    )

    return KnowledgeStore(
        HashEmbedder(),
        "test_lens_kb",
        client=client
    )


def make_note(title, body, tags):
    return Note(
        path=f"{title}.md",
        title=title,
        body=body,
        tags=tags
    )


def test_store_and_search(store):
    note = make_note(
        "Подряпини",
        "Подряпини на поверхні оптичної лінзи.",
        ["дефекти"]
    )

    chunks = chunk_note(note)

    store.replace_note(chunks, "hash-1", note.tags)

    assert store.count() == 1
    assert store.indexed_hashes() == {
        "Подряпини.md": "hash-1"
    }

    hits = store.search("Подряпини лінзи")

    assert hits
    assert hits[0].title == "Подряпини"


def test_tag_filter(store):
    first = make_note(
        "Подряпини",
        "Дефекти поверхні.",
        ["дефекти"]
    )

    second = make_note(
        "Морфологія",
        "Обробка бінарних зображень.",
        ["opencv"]
    )

    store.replace_note(
        chunk_note(first), "hash-1", first.tags
    )

    store.replace_note(
        chunk_note(second), "hash-2", second.tags
    )

    hits = store.search(
        "Обробка", k=4, tag="opencv"
    )

    assert len(hits) == 1
    assert hits[0].title == "Морфологія"


def test_replace_and_delete(store):
    note = make_note(
        "Подряпини",
        "## Опис\nПерший текст.\n"
        "## Приклад\nДругий текст.",
        ["дефекти"]
    )

    store.replace_note(
        chunk_note(note), "hash-1", note.tags
    )

    assert store.count() == 2

    note.body = "## Опис\nОновлений текст."

    store.replace_note(
        chunk_note(note), "hash-2", note.tags
    )

    assert store.count() == 1
    assert store.indexed_hashes() == {
        note.path: "hash-2"
    }

    store.delete_note(note.path)

    assert store.count() == 0


def test_embedder_mismatch(store):
    with pytest.raises(EmbedderMismatch):
        KnowledgeStore(
            HashEmbedder(dim=128),
            collection=store.name,
            client=store.client
        )
