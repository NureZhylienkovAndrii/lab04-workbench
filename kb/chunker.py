import hashlib
import re
import textwrap

from dataclasses import dataclass

from .vault import Note, strip_wikilinks


HEADING = re.compile(
    r"^(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$"
)


@dataclass
class Chunk:
    id: str
    path: str
    title: str
    heading: str
    ordinal: int
    text: str
    embed_text: str


def _split_text(text: str, max_chars: int) -> list[str]:
    if max_chars <= 0:
        raise ValueError("max_chars must be positive")

    text = text.strip()

    if not text:
        return []

    if len(text) <= max_chars:
        return [text]

    paragraphs = re.split(r"\n[ \t]*\n", text)

    result = []
    current = ""

    for paragraph in paragraphs:
        paragraph = paragraph.strip()

        if not paragraph:
            continue

        if len(paragraph) > max_chars:
            if current:
                result.append(current)
                current = ""

            result.extend(
                textwrap.wrap(
                    paragraph,
                    width=max_chars,
                    break_long_words=True,
                    break_on_hyphens=False,
                    replace_whitespace=False
                )
            )
            continue

        candidate = (
            current + "\n\n" + paragraph
            if current else paragraph
        )

        if len(candidate) <= max_chars:
            current = candidate
        else:
            result.append(current)
            current = paragraph

    if current:
        result.append(current)

    return result


def chunk_note(
    note: Note,
    max_chars: int = 1200
) -> list[Chunk]:
    if max_chars <= 0:
        raise ValueError("max_chars must be positive")

    sections = []
    headings = []
    buffer = []

    def flush():
        text = "\n".join(buffer).strip()

        if text:
            heading = " > ".join(
                title for _, title in headings
            ) or note.title

            sections.append((heading, text))

        buffer.clear()

    for line in note.body.splitlines():
        match = HEADING.match(line)

        if match:
            flush()

            level = len(match.group(1))
            title = match.group(2).strip()

            while headings and headings[-1][0] >= level:
                headings.pop()

            if not (level == 1 and title == note.title):
                headings.append((level, title))
        else:
            buffer.append(line)

    flush()

    chunks = []

    for heading, text in sections:
        for part in _split_text(text, max_chars):
            ordinal = len(chunks)

            chunk_id = hashlib.sha256(
                f"{note.path}:{ordinal}".encode("utf-8")
            ).hexdigest()

            embed_text = (
                f"Нотатка: {note.title}\n"
                f"Розділ: {heading}\n"
                f"Теги: {', '.join(note.tags)}\n"
                f"Альтернативні назви: "
                f"{', '.join(note.aliases)}\n\n"
                f"{strip_wikilinks(part)}"
            )

            chunks.append(
                Chunk(
                    id=chunk_id,
                    path=note.path,
                    title=note.title,
                    heading=heading,
                    ordinal=ordinal,
                    text=part,
                    embed_text=embed_text
                )
            )

    return chunks
