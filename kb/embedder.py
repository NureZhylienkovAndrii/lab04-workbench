import hashlib
import math
import re

from typing import Protocol

from google import genai
from google.genai import types

from .config import PROJECT_ROOT
from dotenv import load_dotenv


load_dotenv(PROJECT_ROOT / ".env")


class Embedder(Protocol):
    name: str
    dim: int
    calls: int

    def embed_documents(
        self, texts: list[str]
    ) -> list[list[float]]: ...

    def embed_query(
        self, text: str
    ) -> list[float]: ...


def _normalize(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vector)) or 1.0
    return [x / norm for x in vector]


class GeminiEmbedder:
    def __init__(
        self,
        model: str = "gemini-embedding-001",
        dim: int = 768,
        batch_size: int = 50
    ):
        if dim <= 0 or batch_size <= 0:
            raise ValueError("Invalid embedding configuration")

        self.model = model
        self.dim = dim
        self.batch_size = batch_size
        self.name = f"{model}:{dim}"
        self.calls = 0
        self._client = None

    def _embed(
        self,
        texts: list[str],
        task: str
    ) -> list[list[float]]:
        if not texts:
            return []

        if any(not text.strip() for text in texts):
            raise ValueError("Embedding text must not be empty")

        if self._client is None:
            self._client = genai.Client()

        vectors = []

        for i in range(0, len(texts), self.batch_size):
            batch = texts[i:i + self.batch_size]

            self.calls += 1

            response = self._client.models.embed_content(
                model=self.model,
                contents=batch,
                config=types.EmbedContentConfig(
                    task_type=task,
                    output_dimensionality=self.dim
                )
            )

            embeddings = response.embeddings or []

            if len(embeddings) != len(batch):
                raise RuntimeError(
                    "Unexpected number of embeddings"
                )

            for embedding in embeddings:
                vector = list(embedding.values or [])

                if len(vector) != self.dim:
                    raise RuntimeError(
                        f"Expected {self.dim} dimensions, "
                        f"received {len(vector)}"
                    )

                if not all(math.isfinite(x) for x in vector):
                    raise RuntimeError("Invalid embedding values")

                vectors.append(_normalize(vector))

        return vectors

    def embed_documents(
        self, texts: list[str]
    ) -> list[list[float]]:
        return self._embed(texts, "RETRIEVAL_DOCUMENT")

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text], "RETRIEVAL_QUERY")[0]


class HashEmbedder:
    def __init__(self, dim: int = 512):
        if dim <= 0:
            raise ValueError("dim must be positive")

        self.dim = dim
        self.name = f"hash-trigram:{dim}"
        self.calls = 0

    def _vector(self, text: str) -> list[float]:
        vector = [0.0] * self.dim

        for word in re.findall(r"\w+", text.lower()):
            padded = f"#{word}#"

            for i in range(len(padded) - 2):
                trigram = padded[i:i + 3]

                digest = hashlib.md5(
                    trigram.encode("utf-8")
                ).digest()

                index = int.from_bytes(
                    digest[:4], "little"
                ) % self.dim

                vector[index] += 1.0

        return _normalize(vector)

    def embed_documents(
        self, texts: list[str]
    ) -> list[list[float]]:
        if not texts:
            return []

        self.calls += 1

        return [self._vector(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        self.calls += 1

        return self._vector(text)
