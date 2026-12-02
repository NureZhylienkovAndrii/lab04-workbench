import json

import pytest

from agent.errors import DecisionError
from agent.reasoning import build_observation, parse_decision


def test_parse_valid_decision():
    expected = {
        "action": "search_knowledge",
        "arguments": {
            "query": "Подряпини"
        },
        "decision_summary": "Пошук інформації"
    }

    result = parse_decision(
        json.dumps(expected, ensure_ascii=False)
    )

    assert result == expected


@pytest.mark.parametrize(
    "payload",
    [
        "",
        None,
        "invalid JSON",
        '{"action":',
        "[]",
        "null",
        "42",
        '"text"'
    ]
)
def test_parse_invalid_decision(payload):
    with pytest.raises(DecisionError):
        parse_decision(payload)


def test_build_observation():
    payload = json.loads(
        build_observation(
            goal="Знайти інформацію про подряпини",
            observations=["Результат пошуку"],
            step=2,
            max_steps=8
        )
    )

    assert payload["goal"] == (
        "Знайти інформацію про подряпини"
    )

    assert payload["current_step"] == 2
    assert payload["max_steps"] == 8
    assert payload["remaining_steps"] == 6

    assert payload["tool_observations"] == [
        "Результат пошуку"
    ]

    assert set(payload["available_actions"]) == {
        "search_knowledge",
        "read_note",
        "finish"
    }


def test_final_step_budget():
    payload = json.loads(
        build_observation(
            goal="Тестовий запит",
            observations=[],
            step=8,
            max_steps=8
        )
    )

    assert payload["remaining_steps"] == 0


def test_observation_preserves_unicode():
    observation = "Дефекти оптичної поверхні"

    result = build_observation(
        goal="Контроль якості лінз",
        observations=[observation],
        step=1,
        max_steps=8
    )

    assert observation in result
