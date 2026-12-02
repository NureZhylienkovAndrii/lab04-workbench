from pathlib import Path
from urllib.parse import urlencode


def resolve_note_path(title: str, paths) -> str | None:
    matches = sorted({
        str(path)
        for path in paths
        if Path(path).stem == title
    })

    if len(matches) != 1:
        return None

    return matches[0]


def obsidian_uri(
    vault_path: str | Path,
    note_path: str,
    heading: str = "",
) -> str:
    vault = Path(vault_path).resolve()
    relative = Path(note_path)

    if relative.is_absolute():
        raise ValueError("Expected relative note path")

    target = (vault / relative).resolve()

    if not target.is_relative_to(vault):
        raise ValueError("Note path is outside the vault")

    if target.suffix.lower() != ".md":
        raise ValueError("Expected Markdown note")

    if not target.is_file():
        raise FileNotFoundError("Note not found")

    file = target.relative_to(vault).with_suffix("").as_posix()

    if heading:
        file += "#" + heading

    params = urlencode({
        "vault": vault.name,
        "file": file,
    })

    return "obsidian://open?" + params


def enrich_sources(
    sources: list[dict],
    paths,
    vault_path: str | Path,
) -> list[dict]:
    result = []

    for source in sources:
        item = dict(source)

        citation = item["citation"][2:-2]
        title, _, heading = citation.partition("#")

        path = item.get("path") or resolve_note_path(
            title, paths
        )

        item["path"] = path
        item["heading"] = heading
        item["uri"] = None

        if path:
            try:
                item["uri"] = obsidian_uri(
                    vault_path,
                    path,
                    heading,
                )
            except (ValueError, OSError):
                pass

        result.append(item)

    return result
