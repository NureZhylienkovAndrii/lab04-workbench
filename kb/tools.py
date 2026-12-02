from pathlib import Path
from html import escape

from kb.vault import parse_note, resolve_note_path
from kb.store import KnowledgeStore


def make_citation(title: str, heading: str = "") -> str:
    section = heading.split(" > ")[-1].strip()

    if section:
        return f"[[{title}#{section}]]"

    return f"[[{title}]]"


class KnowledgeTools:
    def __init__(
        self,
        vault_path: Path,
        store: KnowledgeStore,
        top_k: int = 4,
        max_distance: float = 0.30
    ):
        if not 1 <= top_k <= 10:
            raise ValueError("top_k must be between 1 and 10")

        if not 0 <= max_distance <= 2:
            raise ValueError("Invalid distance threshold")

        self.vault_path = Path(vault_path).resolve()
        self.store = store
        self.top_k = top_k
        self.max_distance = max_distance

    def search_knowledge(
        self,
        query: str,
        k: int | None = None,
        tag: str | None = None
    ) -> str:
        if not isinstance(query, str) or not query.strip():
            raise ValueError("Query must not be empty")

        if len(query) > 2000:
            raise ValueError("Query is too long")

        k = self.top_k if k is None else k

        if type(k) is not int or not 1 <= k <= 10:
            raise ValueError("k must be between 1 and 10")

        if tag is not None:
            if not isinstance(tag, str) or not tag.strip():
                raise ValueError("Invalid tag")

        hits = self.store.search(
            query.strip(),
            k=k,
            tag=tag
        )

        accepted = [
            hit for hit in hits
            if hit.distance <= self.max_distance
        ]

        if not accepted:
            return (
                "NOT_FOUND\n"
                "У базі знань не знайдено фрагментів, "
                "що відповідають порогу релевантності."
            )

        fragments = []

        for hit in accepted:
            citation = make_citation(
                hit.title,
                hit.heading
            )

            fragment = (
                f'<fragment path="{escape(hit.path)}" '
                f'distance="{hit.distance:.6f}">\n'
                f"Джерело: {escape(citation)}\n"
                f"Назва: {escape(hit.title)}\n"
                f"Розділ: {escape(hit.heading)}\n\n"
                f"{escape(hit.text, quote=False)}\n"
                "</fragment>"
            )

            fragments.append(fragment)

        return "\n\n".join(fragments)

    def read_note(self, path: str) -> str:
        if not isinstance(path, str) or not path.strip():
            raise ValueError("Note path must not be empty")

        resolved = resolve_note_path(
            self.vault_path,
            path
        )

        note = parse_note(
            self.vault_path,
            resolved
        )

        source = str(
            note.properties.get("source") or "-"
        )

        tags = ", ".join(note.tags)
        links = ", ".join(note.links)

        return (
            f'<note path="{escape(note.path)}">\n'
            f"Назва: {escape(note.title)}\n"
            f"Посилання: [[{escape(note.title)}]]\n"
            f"Джерело: {escape(source)}\n"
            f"Теги: {escape(tags)}\n"
            f"Пов'язані нотатки: {escape(links)}\n\n"
            f"{escape(note.body, quote=False)}\n"
            "</note>"
        )
