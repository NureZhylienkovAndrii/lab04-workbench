import pytest

from kb.chunker import chunk_note
from kb.vault import Note


def make_note(body):
    return Note(
        path="Дефекти/Подряпини.md",
        title="Подряпини",
        body=body,
        tags=["дефекти"],
        aliases=["scratch"]
    )


def test_split_by_headings():
    note = make_note(
        "# Подряпини\n\n"
        "## Опис\n\n"
        "Текст опису.\n\n"
        "## Приклад\n\n"
        "Текст прикладу."
    )

    chunks = chunk_note(note)

    assert len(chunks) == 2
    assert chunks[0].heading == "Опис"
    assert chunks[1].heading == "Приклад"


def test_nested_headings():
    note = make_note(
        "## Методи\n\n"
        "### Canny\n\n"
        "Виділення меж."
    )

    chunks = chunk_note(note)

    assert chunks[0].heading == "Методи > Canny"


def test_chunk_size_limit():
    note = make_note(
        "## Опис\n\n" + "Подряпина на поверхні. " * 100
    )

    chunks = chunk_note(note, max_chars=200)

    assert len(chunks) > 1
    assert all(len(c.text) <= 200 for c in chunks)


def test_unique_and_stable_ids():
    note = make_note(
        "## Опис\n\n"
        "Перший фрагмент.\n\n"
        "## Приклад\n\n"
        "Другий фрагмент."
    )

    first = chunk_note(note)
    second = chunk_note(note)

    assert [c.id for c in first] == [c.id for c in second]
    assert len({c.id for c in first}) == len(first)


def test_embedding_metadata():
    note = make_note(
        "## Опис\n\n"
        "Див. [[Вибоїни|локальні пошкодження]]."
    )

    chunk = chunk_note(note)[0]

    assert "Подряпини" in chunk.embed_text
    assert "дефекти" in chunk.embed_text
    assert "scratch" in chunk.embed_text
    assert "локальні пошкодження" in chunk.embed_text
    assert "[[" not in chunk.embed_text


def test_empty_note():
    note = make_note("# Подряпини\n\n## Опис")

    assert chunk_note(note) == []


def test_invalid_chunk_size():
    note = make_note("Текст нотатки.")

    with pytest.raises(ValueError):
        chunk_note(note, max_chars=0)
