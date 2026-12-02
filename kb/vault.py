import hashlib
import re

from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

import frontmatter


WIKILINK = re.compile(
    r"\[\[([^\]|#]+)(?:#([^\]|]*))?(?:\|([^\]]+))?\]\]"
)

INLINE_TAG = re.compile(
    r"""(?<![\w&#])#([^\s#\[\]()`,.;:!?"']+)"""
)


@dataclass
class Note:
    path: str
    title: str
    body: str
    tags: list[str] = field(default_factory=list)
    aliases: list[str] = field(default_factory=list)
    links: list[str] = field(default_factory=list)
    properties: dict = field(default_factory=dict)
    content_hash: str = ""


def _as_list(value) -> list[str]:
    if value is None:
        return []

    if isinstance(value, str):
        return [
            item.strip()
            for item in value.split(",")
            if item.strip()
        ]

    if isinstance(value, (list, tuple, set)):
        return [
            str(item).strip()
            for item in value
            if str(item).strip()
        ]

    return [str(value).strip()]


def _is_hidden(path: Path) -> bool:
    return any(
        part.startswith((".", "_"))
        for part in path.parts
    )


def strip_wikilinks(text: str) -> str:
    return WIKILINK.sub(
        lambda match: (
            match.group(3) or match.group(1)
        ).strip(),
        text
    )


def parse_note(vault: Path, file: Path) -> Note:
    vault = vault.resolve()
    file = file.resolve()

    if not file.is_relative_to(vault):
        raise ValueError(f"path outside the vault: {file}")

    relative = file.relative_to(vault)

    if _is_hidden(relative) or file.suffix.lower() != ".md":
        raise ValueError(f"invalid note path: {relative}")

    raw = file.read_bytes()
    post = frontmatter.loads(raw.decode("utf-8"))

    tags = _as_list(post.get("tags"))
    tags.extend(INLINE_TAG.findall(post.content))

    tags = list(dict.fromkeys(
        tag.lstrip("#") for tag in tags
        if tag.lstrip("#")
    ))

    return Note(
        path=relative.as_posix(),
        title=str(post.get("title") or file.stem),
        body=post.content,
        tags=tags,
        aliases=_as_list(post.get("aliases")),
        links=sorted({
            match.group(1).strip()
            for match in WIKILINK.finditer(post.content)
        }),
        properties={
            key: str(value)
            for key, value in post.metadata.items()
        },
        content_hash=hashlib.sha256(raw).hexdigest(),
    )


def iter_notes(vault: Path) -> Iterator[Note]:
    vault = vault.resolve()

    for file in sorted(vault.rglob("*.md")):
        if _is_hidden(file.relative_to(vault)):
            continue

        if not file.resolve().is_relative_to(vault):
            continue

        if file.is_file():
            yield parse_note(vault, file)


def resolve_note_path(vault: Path, name: str) -> Path:
    vault = vault.resolve()

    candidate = (
        name.strip()
        .strip("[]")
        .split("#")[0]
        .split("|")[0]
        .strip()
    )

    if not candidate:
        raise ValueError("empty note name")

    candidate = candidate.replace("\\", "/")

    if not candidate.endswith(".md"):
        candidate += ".md"

    candidate_path = Path(candidate)

    if candidate_path.is_absolute() or ".." in candidate_path.parts:
        raise ValueError(f"path outside the vault: {name!r}")

    if _is_hidden(candidate_path):
        raise ValueError(f"invalid note path: {name!r}")

    target = (vault / candidate_path).resolve()

    if not target.is_relative_to(vault):
        raise ValueError(f"path outside the vault: {name!r}")

    if _is_hidden(target.relative_to(vault)):
        raise ValueError(f"invalid note path: {name!r}")

    if target.is_file():
        return target

    if len(candidate_path.parts) > 1:
        raise FileNotFoundError(name)

    stem = candidate_path.stem.casefold()
    matches = []

    for file in vault.rglob("*.md"):
        if _is_hidden(file.relative_to(vault)):
            continue

        resolved = file.resolve()

        if not resolved.is_relative_to(vault):
            continue

        if _is_hidden(resolved.relative_to(vault)):
            continue

        if file.is_file() and file.stem.casefold() == stem:
            matches.append(resolved)

    matches = sorted(set(matches))

    if len(matches) > 1:
        raise ValueError(f"ambiguous note name: {name!r}")

    if matches:
        return matches[0]

    raise FileNotFoundError(name)
