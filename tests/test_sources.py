from urllib.parse import parse_qs, urlparse

import pytest

from workbench.sources import (
    enrich_sources,
    obsidian_uri,
    resolve_note_path,
)


def test_resolve_note():
    result = resolve_note_path(
        "Подряпини",
        ["Дефекти/Подряпини.md"],
    )

    assert result == "Дефекти/Подряпини.md"


def test_ambiguous_note():
    result = resolve_note_path(
        "Подряпини",
        [
            "Дефекти/Подряпини.md",
            "Методи/Подряпини.md",
        ],
    )

    assert result is None


def test_unicode_uri(tmp_path):
    folder = tmp_path / "Дефекти"
    folder.mkdir()

    note = folder / "Подряпини.md"
    note.write_text("# Опис", encoding="utf-8")

    uri = obsidian_uri(
        tmp_path,
        "Дефекти/Подряпини.md",
        "Опис",
    )

    parsed = urlparse(uri)
    params = parse_qs(parsed.query)

    assert parsed.scheme == "obsidian"
    assert params["file"] == ["Дефекти/Подряпини#Опис"]


def test_path_traversal(tmp_path):
    with pytest.raises(ValueError):
        obsidian_uri(
            tmp_path,
            "../secret.md",
        )


def test_missing_note(tmp_path):
    sources = [
        {
            "citation": "[[Подряпини#Опис]]",
            "title": "Подряпини",
        }
    ]

    result = enrich_sources(
        sources,
        ["Подряпини.md"],
        tmp_path,
    )

    assert result[0]["uri"] is None
