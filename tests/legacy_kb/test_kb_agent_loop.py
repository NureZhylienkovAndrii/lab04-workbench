import pytest

from agent.errors import DecisionError
from agent.loop import run_agent


PATH = "Дефекти/Подряпини.md"
CITATION = "[[Подряпини#Пояснення]]"

SEARCH_RESULT = (
    f'<fragment path="{PATH}" distance="0.200000">\n'
    f"Джерело: {CITATION}\n"
    "Назва: Подряпини\n"
    "Розділ: Пояснення\n\n"
    "Подряпини є поверхневими дефектами.\n"
    "</fragment>"
)

NOTE_RESULT = (
    f'<note path="{PATH}">\n'
    "Назва: Подряпини\n"
    "Посилання: [[Подряпини]]\n\n"
    "# Подряпини\n\n"
    "## Пояснення\n\n"
    "Подряпини є поверхневими дефектами.\n"
    "</note>"
)

NOT_FOUND = (
    "NOT_FOUND\n"
    "Релевантних фрагментів не знайдено."
)


class FakeTools:
    def __init__(self, search_results=None):
        self.search_results = iter(
            search_results
            if search_results is not None
            else [SEARCH_RESULT]
        )
        self.searches = []
        self.reads = []

    def search_knowledge(self, query, k=None, tag=None):
        self.searches.append({
            "query": query,
            "k": k,
            "tag": tag
        })

        return next(self.search_results, NOT_FOUND)

    def read_note(self, path):
        self.reads.append(path)
        return NOTE_RESULT


def decision(action, **arguments):
    return {
        "action": action,
        "arguments": arguments,
        "decision_summary": f"Execute {action}"
    }


def scripted(*decisions):
    sequence = iter(decisions)

    def decide(goal, observations, step, max_steps):
        result = next(sequence)

        if isinstance(result, Exception):
            raise result

        return result

    return decide


def execute(tools, *decisions, **limits):
    return run_agent(
        goal="Тестовий запит",
        tools=tools,
        decide=scripted(*decisions),
        verbose=False,
        **limits
    )


def test_search_read_finish():
    tools = FakeTools()

    state = execute(
        tools,
        decision("search_knowledge", query="Подряпини"),
        decision("read_note", path=PATH),
        decision(
            "finish",
            answer=f"Поверхневі дефекти {CITATION}"
        )
    )

    assert state.finished
    assert state.stop_reason == "finish"
    assert state.step == 3
    assert state.llm_calls == 3
    assert state.tool_calls == 2
    assert state.search_calls == 1
    assert state.read_calls == 1
    assert PATH in state.available_paths
    assert PATH in state.read_paths
    assert CITATION in state.citations
    assert "[[Подряпини]]" in state.citations

    assert [r["action"] for r in state.trace] == [
        "search_knowledge",
        "read_note",
        "finish"
    ]


def test_finish_without_search_rejected():
    state = execute(
        FakeTools(),
        decision("finish", answer="Передчасна відповідь"),
        decision("search_knowledge", query="Подряпини"),
        decision("finish", answer=f"Дефекти {CITATION}")
    )

    assert state.trace[0]["action"] == "rejected"
    assert "before finish" in state.observations[0]
    assert state.stop_reason == "finish"


def test_unknown_note_path_rejected():
    tools = FakeTools()

    state = execute(
        tools,
        decision("search_knowledge", query="Подряпини"),
        decision("read_note", path="unknown.md"),
        decision("finish", answer=f"Дефекти {CITATION}")
    )

    assert state.trace[1]["action"] == "rejected"
    assert state.read_calls == 0
    assert tools.reads == []


def test_duplicate_search_rejected():
    tools = FakeTools()

    state = execute(
        tools,
        decision("search_knowledge", query="Подряпини"),
        decision("search_knowledge", query="Подряпини"),
        decision("finish", answer=f"Дефекти {CITATION}")
    )

    assert state.trace[1]["action"] == "rejected"
    assert state.search_calls == 1
    assert len(tools.searches) == 1


def test_duplicate_read_rejected():
    tools = FakeTools()

    state = execute(
        tools,
        decision("search_knowledge", query="Подряпини"),
        decision("read_note", path=PATH),
        decision("read_note", path=PATH),
        decision("finish", answer="Дефекти [[Подряпини]]")
    )

    assert state.trace[2]["action"] == "rejected"
    assert state.read_calls == 1
    assert tools.reads == [PATH]


def test_unknown_citation_rejected():
    state = execute(
        FakeTools(),
        decision("search_knowledge", query="Подряпини"),
        decision("finish", answer="Дані [[Вигадана нотатка]]"),
        decision("finish", answer=f"Дефекти {CITATION}")
    )

    assert state.trace[1]["action"] == "rejected"
    assert "unknown citations" in state.observations[1]
    assert state.stop_reason == "finish"


def test_not_found_then_finish():
    tools = FakeTools([NOT_FOUND, NOT_FOUND])

    state = execute(
        tools,
        decision("search_knowledge", query="Лазер"),
        decision("search_knowledge", query="Довжина хвилі"),
        decision("finish", answer="Інформація відсутня.")
    )

    assert state.stop_reason == "finish"
    assert state.not_found_count == 2
    assert state.search_calls == 2
    assert state.citations == set()
    assert state.final_answer == "Інформація відсутня."


def test_not_found_retry_limit():
    tools = FakeTools([NOT_FOUND, NOT_FOUND])

    state = execute(
        tools,
        decision("search_knowledge", query="Лазер"),
        decision("search_knowledge", query="Довжина хвилі"),
        decision("search_knowledge", query="Інтерферометр"),
        decision("finish", answer="Інформація відсутня.")
    )

    assert state.trace[2]["action"] == "rejected"
    assert state.search_calls == 2
    assert state.not_found_count == 2
    assert len(tools.searches) == 2


def test_max_steps():
    state = execute(
        FakeTools(),
        decision("search_knowledge", query="Подряпини"),
        max_steps=1,
        max_llm_calls=8
    )

    assert state.finished
    assert state.stop_reason == "max_steps"
    assert state.step == 1
    assert state.llm_calls == 1


def test_max_llm_calls():
    state = execute(
        FakeTools(),
        decision("search_knowledge", query="Подряпини"),
        max_steps=8,
        max_llm_calls=1
    )

    assert state.finished
    assert state.stop_reason == "max_llm_calls"
    assert state.llm_calls == 1


def test_invalid_action_recovery():
    state = execute(
        FakeTools(),
        decision("unknown_action"),
        decision("search_knowledge", query="Подряпини"),
        decision("finish", answer=f"Дефекти {CITATION}")
    )

    assert state.trace[0]["action"] == "rejected"
    assert state.stop_reason == "finish"
    assert state.llm_calls == 3
    assert state.tool_calls == 1


def test_decision_error_recovery():
    state = execute(
        FakeTools(),
        DecisionError("invalid JSON"),
        decision("search_knowledge", query="Подряпини"),
        decision("finish", answer=f"Дефекти {CITATION}")
    )

    assert state.trace[0]["action"] == "rejected"
    assert state.observations[0] == "ERROR: invalid JSON"
    assert state.stop_reason == "finish"


@pytest.mark.parametrize(
    "max_steps,max_llm_calls",
    [(0, 8), (8, 0), (-1, 8), (8, -1)]
)
def test_invalid_limits(max_steps, max_llm_calls):
    with pytest.raises(ValueError):
        execute(
            FakeTools(),
            max_steps=max_steps,
            max_llm_calls=max_llm_calls
        )
