from types import SimpleNamespace

from workbench.kb_assistant import ask, extract_sources


class FakeStore:
    def __init__(self, count=58):
        self.size = count
        self.embedder = SimpleNamespace(calls=0)

    def count(self):
        return self.size


def make_factory(tmp_path, count=58):
    vault = tmp_path / "kb-vault"
    vault.mkdir()

    note = vault / "Подряпини.md"
    note.write_text(
        "# Подряпини\n\n## Опис\n\nТестовий текст.",
        encoding="utf-8",
    )

    store = FakeStore(count)

    cfg = SimpleNamespace(
        vault_path=vault,
        top_k=4,
        max_distance=0.30,
    )

    return lambda: (store, cfg)


def make_state(**changes):
    values = {
        "final_answer": (
            "Подряпини є лінійними неоднорідностями. "
            "[[Подряпини#Опис]]"
        ),
        "stop_reason": "finish",
        "citations": {"[[Подряпини#Опис]]"},
        "available_paths": {"Подряпини.md"},
        "read_paths": set(),
        "step": 2,
        "llm_calls": 2,
        "tool_calls": 1,
        "search_calls": 1,
        "read_calls": 0,
        "not_found_count": 0,
        "trace": [{"step": 1, "action": "search_knowledge"}],
    }

    values.update(changes)

    return SimpleNamespace(**values)


def test_successful_answer(tmp_path):
    result = ask(
        "Що таке подряпини?",
        store_factory=make_factory(tmp_path),
        agent_runner=lambda *args, **kwargs: make_state(),
    )

    assert result["status"] == "success"
    assert result["llm_calls"] == 2
    assert result["tokens"] is None
    assert len(result["sources"]) == 1


def test_source_uri(tmp_path):
    result = ask(
        "Що таке подряпини?",
        store_factory=make_factory(tmp_path),
        agent_runner=lambda *args, **kwargs: make_state(),
    )

    source = result["sources"][0]

    assert source["path"] == "Подряпини.md"
    assert source["heading"] == "Опис"
    assert source["uri"].startswith("obsidian://open?")


def test_unknown_citation_excluded():
    answer = (
        "[[Подряпини#Опис]] "
        "[[Вигадане джерело#Опис]]"
    )

    sources = extract_sources(
        answer,
        {"[[Подряпини#Опис]]"},
    )

    assert len(sources) == 1
    assert sources[0]["citation"] == "[[Подряпини#Опис]]"


def test_invalid_question():
    def forbidden():
        raise AssertionError("Store must not be initialized")

    result = ask(
        " ",
        store_factory=forbidden,
    )

    assert result["status"] == "rejected"
    assert result["llm_calls"] == 0


def test_long_question():
    result = ask("а" * 2001)

    assert result["status"] == "rejected"


def test_not_found(tmp_path):
    state = make_state(
        final_answer="Інформацію не знайдено.",
        citations=set(),
        available_paths=set(),
        not_found_count=1,
    )

    result = ask(
        "Невідомий дефект",
        store_factory=make_factory(tmp_path),
        agent_runner=lambda *args, **kwargs: state,
    )

    assert result["status"] == "not_found"
    assert result["sources"] == []


def test_unverified_answer(tmp_path):
    state = make_state(
        final_answer="Відповідь без джерел.",
        citations=set(),
    )

    result = ask(
        "Що таке подряпини?",
        store_factory=make_factory(tmp_path),
        agent_runner=lambda *args, **kwargs: state,
    )

    assert result["status"] == "unverified"


def test_execution_limit(tmp_path):
    state = make_state(
        stop_reason="max_llm_calls",
        final_answer="Досягнуто обмеження.",
    )

    result = ask(
        "Що таке подряпини?",
        store_factory=make_factory(tmp_path),
        agent_runner=lambda *args, **kwargs: state,
    )

    assert result["status"] == "incomplete"
    assert result["stop_reason"] == "max_llm_calls"


def test_api_error(tmp_path):
    def failing_agent(*args, **kwargs):
        raise RuntimeError("API unavailable")

    result = ask(
        "Що таке подряпини?",
        store_factory=make_factory(tmp_path),
        agent_runner=failing_agent,
    )

    assert result["status"] == "error"
    assert result["error"] == "RuntimeError"
    assert "API unavailable" not in result["answer"]
