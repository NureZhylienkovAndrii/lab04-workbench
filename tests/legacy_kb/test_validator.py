import pytest

from agent.errors import DecisionError
from agent.validator import validate_decision


def decision(action, arguments, summary="Тестове рішення"):
    return {
        "action": action,
        "arguments": arguments,
        "decision_summary": summary
    }


@pytest.mark.parametrize(
    "action,arguments",
    [
        (
            "search_knowledge",
            {"query": "Подряпини"}
        ),
        (
            "search_knowledge",
            {
                "query": "Морфологічні операції",
                "k": 4,
                "tag": "opencv"
            }
        ),
        (
            "read_note",
            {"path": "Дефекти/Подряпини.md"}
        ),
        (
            "finish",
            {"answer": "Результат пошуку"}
        )
    ]
)
def test_valid_actions(action, arguments):
    validate_decision(
        decision(action, arguments)
    )


@pytest.mark.parametrize(
    "action",
    [
        "lookup_defect",
        "suggest_detection_method",
        "delete_note",
        "write_note",
        "unknown_action",
        "",
        None,
        123
    ]
)
def test_unknown_action(action):
    with pytest.raises(
        DecisionError,
        match="unknown action"
    ):
        validate_decision(
            decision(action, {})
        )


@pytest.mark.parametrize(
    "action",
    [
        "search_knowledge",
        "read_note",
        "finish"
    ]
)
def test_missing_required_argument(action):
    with pytest.raises(
        DecisionError,
        match="missing arguments"
    ):
        validate_decision(
            decision(action, {})
        )


@pytest.mark.parametrize(
    "action,arguments",
    [
        (
            "search_knowledge",
            {
                "query": "Подряпини",
                "unexpected": True
            }
        ),
        (
            "read_note",
            {
                "path": "Подряпини.md",
                "content": "Новий текст"
            }
        ),
        (
            "finish",
            {
                "answer": "Відповідь",
                "extra": "Дані"
            }
        )
    ]
)
def test_unexpected_argument(action, arguments):
    with pytest.raises(
        DecisionError,
        match="unexpected arguments"
    ):
        validate_decision(
            decision(action, arguments)
        )


@pytest.mark.parametrize(
    "value",
    ["", "   ", None, 123, [], {}]
)
def test_invalid_query(value):
    with pytest.raises(DecisionError):
        validate_decision(
            decision(
                "search_knowledge",
                {"query": value}
            )
        )


@pytest.mark.parametrize(
    "value",
    [0, -1, 11, 100, 4.5, "4", True, None]
)
def test_invalid_k(value):
    with pytest.raises(
        DecisionError,
        match="k must be an integer"
    ):
        validate_decision(
            decision(
                "search_knowledge",
                {
                    "query": "Подряпини",
                    "k": value
                }
            )
        )


@pytest.mark.parametrize("value", [1, 4, 10])
def test_valid_k(value):
    validate_decision(
        decision(
            "search_knowledge",
            {
                "query": "Подряпини",
                "k": value
            }
        )
    )


@pytest.mark.parametrize(
    "value",
    ["", "   ", None, 123]
)
def test_invalid_tag(value):
    with pytest.raises(DecisionError):
        validate_decision(
            decision(
                "search_knowledge",
                {
                    "query": "Подряпини",
                    "tag": value
                }
            )
        )


@pytest.mark.parametrize(
    "value",
    ["", "   ", None, 123]
)
def test_invalid_path(value):
    with pytest.raises(DecisionError):
        validate_decision(
            decision(
                "read_note",
                {"path": value}
            )
        )


@pytest.mark.parametrize(
    "value",
    ["", "   ", None, 123]
)
def test_invalid_answer(value):
    with pytest.raises(DecisionError):
        validate_decision(
            decision(
                "finish",
                {"answer": value}
            )
        )


def test_query_length_limit():
    validate_decision(
        decision(
            "search_knowledge",
            {"query": "а" * 2000}
        )
    )

    with pytest.raises(
        DecisionError,
        match="query is too long"
    ):
        validate_decision(
            decision(
                "search_knowledge",
                {"query": "а" * 2001}
            )
        )


@pytest.mark.parametrize(
    "value",
    [None, [], "text", 123]
)
def test_invalid_decision_object(value):
    with pytest.raises(
        DecisionError,
        match="decision must be a JSON object"
    ):
        validate_decision(value)


@pytest.mark.parametrize(
    "value",
    [None, [], "text", 123]
)
def test_invalid_arguments_object(value):
    with pytest.raises(
        DecisionError,
        match="arguments must be a JSON object"
    ):
        validate_decision(
            decision("search_knowledge", value)
        )


@pytest.mark.parametrize(
    "value",
    ["", "   ", None, 123]
)
def test_invalid_summary(value):
    with pytest.raises(
        DecisionError,
        match="decision_summary"
    ):
        validate_decision(
            decision(
                "finish",
                {"answer": "Відповідь"},
                summary=value
            )
        )


def test_missing_summary():
    with pytest.raises(
        DecisionError,
        match="decision_summary"
    ):
        validate_decision({
            "action": "finish",
            "arguments": {
                "answer": "Відповідь"
            }
        })
