import math

from kb.embedder import HashEmbedder


def test_embedding_dimensions():
    embedder = HashEmbedder(dim=256)

    vector = embedder.embed_query("Оптична лінза")

    assert len(vector) == 256


def test_embedding_normalization():
    embedder = HashEmbedder()

    vector = embedder.embed_query("Дефекти поверхні")

    norm = math.sqrt(sum(x*x for x in vector))

    assert abs(norm - 1.0) < 1e-9


def test_embedding_deterministic():
    first = HashEmbedder()
    second = HashEmbedder()

    assert first.embed_query(
        "Подряпини"
    ) == second.embed_query(
        "Подряпини"
    )


def test_embedding_similarity():
    embedder = HashEmbedder()

    query = embedder.embed_query("Подряпини лінзи")

    same, different = embedder.embed_documents([
        "Подряпини лінзи",
        "Приготування супу"
    ])

    same_score = sum(
        a*b for a, b in zip(query, same)
    )

    different_score = sum(
        a*b for a, b in zip(query, different)
    )

    assert same_score > different_score
    assert abs(same_score - 1.0) < 1e-9
