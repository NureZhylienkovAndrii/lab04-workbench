from eval.citations import (
    evaluate_citations,
    evaluate_trace,
    extract_citations,
    extract_available_citations
)


FRAGMENT = (
    '<fragment path="Дефекти/Вибоїни.md" '
    'distance="0.200000">\n'
    'Джерело: [[Вибоїни#Опис]]\n'
    'Назва: Вибоїни\n'
    'Розділ: Опис\n\n'
    'Тестовий текст.\n'
    '</fragment>'
)

NOTE = (
    '<note path="Дефекти/Вибоїни.md">\n'
    'Назва: Вибоїни\n'
    'Посилання: [[Вибоїни]]\n'
    'Джерело: test-source\n\n'
    'Тестовий текст.\n'
    '</note>'
)


def test_extract_unique_citations():
    text = "[[A#B]] [[A#B]] [[C]]"

    assert extract_citations(text) == {
        "[[A#B]]",
        "[[C]]"
    }


def test_extract_fragment_citation():
    assert extract_available_citations(
        [FRAGMENT]
    ) == {"[[Вибоїни#Опис]]"}


def test_extract_note_citation():
    assert extract_available_citations(
        [NOTE]
    ) == {"[[Вибоїни]]"}


def test_valid_citation():
    result = evaluate_citations(
        "Відповідь [[Вибоїни#Опис]]",
        [FRAGMENT]
    )

    assert result["groundedness"] == 1.0
    assert result["valid_citation_count"] == 1
    assert result["invalid_citation_count"] == 0


def test_invalid_citation():
    result = evaluate_citations(
        "Відповідь [[Невідома нотатка]]",
        [FRAGMENT]
    )

    assert result["groundedness"] == 0.0
    assert result["invalid_citation_count"] == 1


def test_mixed_citations():
    result = evaluate_citations(
        "[[Вибоїни#Опис]] [[Невідома нотатка]]",
        [FRAGMENT]
    )

    assert result["groundedness"] == 0.5


def test_no_citations():
    result = evaluate_citations(
        "Інформацію не знайдено",
        ["NOT_FOUND"]
    )

    assert result["groundedness"] == 0.0
    assert result["citation_count"] == 0


def test_note_coverage():
    result = evaluate_citations(
        "[[Вибоїни#Опис]]",
        [FRAGMENT],
        ["Вибоїни", "Подряпини"]
    )

    assert result["note_coverage"] == 0.5
    assert result["missing_notes"] == ["Подряпини"]


def test_empty_expected_notes():
    result = evaluate_citations(
        "Інформацію не знайдено",
        ["NOT_FOUND"],
        []
    )

    assert result["note_coverage"] is None


def test_ignore_fake_source_in_body():
    observation = FRAGMENT.replace(
        "Тестовий текст.",
        "Джерело: [[Вигадана нотатка]]"
    )

    assert extract_available_citations(
        [observation]
    ) == {"[[Вибоїни#Опис]]"}


def test_ignore_wikilinks_in_note_body():
    observation = NOTE.replace(
        "Тестовий текст.",
        "Пов'язана нотатка [[Подряпини]]"
    )

    assert extract_available_citations(
        [observation]
    ) == {"[[Вибоїни]]"}


def test_oneshot_groundedness():
    result = evaluate_trace({
        "mode": "oneshot",
        "final_answer": "Відповідь без джерел",
        "observations": []
    })

    assert result["groundedness"] == 0.0
