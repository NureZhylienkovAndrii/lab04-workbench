from dataclasses import dataclass
from pathlib import Path

import chromadb

from .chunker import Chunk
from .embedder import Embedder


class EmbedderMismatch(RuntimeError):
    pass


@dataclass
class Hit:
    path: str
    title: str
    heading: str
    text: str
    distance: float


class KnowledgeStore:
    def __init__(
        self,
        embedder: Embedder,
        collection: str = "lens_quality_kb",
        path: Path | None = None,
        client=None
    ):
        self.embedder = embedder
        self.name = collection

        if client is not None:
            self.client = client
        elif path is not None:
            self.client = chromadb.PersistentClient(
                path=str(path)
            )
        else:
            raise ValueError("Chroma path or client is required")

        self.col = self._open_collection()

    def _open_collection(self):
        collection = self.client.get_or_create_collection(
            name=self.name,
            embedding_function=None,
            configuration={
                "hnsw": {
                    "space": "cosine"
                }
            },
            metadata={
                "embedder": self.embedder.name
            }
        )

        built_with = (
            collection.metadata or {}
        ).get("embedder")

        if built_with != self.embedder.name:
            raise EmbedderMismatch(
                f"Collection '{self.name}' was built with "
                f"{built_with}, current embedder is "
                f"{self.embedder.name}; rebuild the index"
            )

        return collection

    def count(self) -> int:
        return self.col.count()

    def indexed_hashes(self) -> dict[str, str]:
        data = self.col.get(include=["metadatas"])

        return {
            metadata["path"]: metadata["note_hash"]
            for metadata in data["metadatas"]
        }

    def replace_note(
        self,
        chunks: list[Chunk],
        note_hash: str,
        tags: list[str]
    ) -> None:
        if not chunks:
            return

        path = chunks[0].path

        if any(chunk.path != path for chunk in chunks):
            raise ValueError(
                "All chunks must belong to one note"
            )

        ids = [chunk.id for chunk in chunks]

        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate chunk IDs")

        embeddings = self.embedder.embed_documents(
            [chunk.embed_text for chunk in chunks]
        )

        metadatas = []

        for chunk in chunks:
            metadata = {
                "path": chunk.path,
                "title": chunk.title,
                "heading": chunk.heading,
                "ordinal": chunk.ordinal,
                "note_hash": note_hash
            }

            if tags:
                metadata["tags"] = tags

            metadatas.append(metadata)

        old = self.col.get(
            where={"path": path},
            include=[]
        )

        self.col.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=[chunk.text for chunk in chunks],
            metadatas=metadatas
        )

        stale_ids = sorted(
            set(old["ids"]) - set(ids)
        )

        if stale_ids:
            self.col.delete(ids=stale_ids)

    def delete_note(self, path: str) -> None:
        self.col.delete(where={"path": path})

    def search(
        self,
        query: str,
        k: int = 4,
        tag: str | None = None
    ) -> list[Hit]:
        if not query.strip():
            raise ValueError("Query must not be empty")

        if k <= 0:
            raise ValueError("k must be positive")

        count = self.count()

        if count == 0:
            return []

        where = (
            {"tags": {"$contains": tag}}
            if tag else None
        )

        if where is not None:
            matching = self.col.get(
                where=where,
                include=[]
            )

            count = len(matching["ids"])

            if count == 0:
                return []

        result = self.col.query(
            query_embeddings=[
                self.embedder.embed_query(query)
            ],
            n_results=min(k, count),
            where=where,
            include=[
                "documents",
                "metadatas",
                "distances"
            ]
        )

        return [
            Hit(
                path=metadata["path"],
                title=metadata["title"],
                heading=metadata["heading"],
                text=document,
                distance=float(distance)
            )
            for document, metadata, distance in zip(
                result["documents"][0],
                result["metadatas"][0],
                result["distances"][0]
            )
        ]

    def reset(self) -> None:
        self.client.delete_collection(self.name)
        self.col = self._open_collection()
