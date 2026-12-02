import chromadb
import pytest

from kb.embedder import HashEmbedder
from kb.store import KnowledgeStore
from kb.indexer import sync_index


@pytest.fixture
def environment(tmp_path):
    vault = tmp_path / "vault"
    vault.mkdir()

    client = chromadb.PersistentClient(
        path=str(tmp_path / "chroma")
    )

    store = KnowledgeStore(
        HashEmbedder(),
        "test_indexer",
        client=client
    )

    return vault, store


def write_note(vault, name, content):
    path = vault / f"{name}.md"

    path.write_text(
        f"# {name}\n\n## Опис\n\n{content}\n",
        encoding="utf-8"
    )

    return path


def test_initial_indexing(environment):
    vault, store = environment

    write_note(vault, "Подряпини", "Дефекти поверхні.")
    write_note(vault, "Вибоїни", "Локальні пошкодження.")

    stats = sync_index(vault, store)

    assert stats.total_notes == 2
    assert stats.added == 2
    assert stats.updated == 0
    assert stats.total_chunks == 2
    assert stats.embedding_calls == 2


def test_unchanged_indexing(environment):
    vault, store = environment

    write_note(vault, "Подряпини", "Дефекти поверхні.")

    sync_index(vault, store)

    stats = sync_index(vault, store)

    assert stats.added == 0
    assert stats.updated == 0
    assert stats.unchanged == 1
    assert stats.embedding_calls == 0


def test_updated_note(environment):
    vault, store = environment

    write_note(vault, "Подряпини", "Початковий текст.")
    write_note(vault, "Вибоїни", "Локальні пошкодження.")

    sync_index(vault, store)

    write_note(vault, "Подряпини", "Оновлений текст.")

    stats = sync_index(vault, store)

    assert stats.updated == 1
    assert stats.unchanged == 1
    assert stats.embedding_calls == 1
    assert stats.total_chunks == 2

    result = store.col.get(
        where={"path": "Подряпини.md"},
        include=["documents"]
    )

    assert result["documents"] == ["Оновлений текст."]


def test_deleted_note(environment):
    vault, store = environment

    path = write_note(
        vault, "Подряпини", "Дефекти поверхні."
    )

    write_note(vault, "Вибоїни", "Локальні пошкодження.")

    sync_index(vault, store)

    path.unlink()

    stats = sync_index(vault, store)

    assert stats.deleted == 1
    assert stats.unchanged == 1
    assert stats.total_chunks == 1
    assert stats.embedding_calls == 0
    assert "Подряпини.md" not in store.indexed_hashes()
