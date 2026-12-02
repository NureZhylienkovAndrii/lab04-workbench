import pytest

from app.schemas import TestCase as LensTestCase
from workbench.config import WorkbenchConfig
from workbench.demo import (
    DEMO_NODES,
    demo_ask,
    demo_team,
)
from workbench.service import WorkbenchService


QUESTION = "Як виявляються подряпини?"

REQUEST = (
    "Сформуй тест-кейси для перевірки "
    "поверхні оптичної лінзи."
)


@pytest.fixture
def service(tmp_path, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")

    vault = tmp_path / "vault"
    vault.mkdir()

    config = WorkbenchConfig(
        db_path=tmp_path / "demo.sqlite3",
        max_runs=20,
        demo=True,
    )

    return WorkbenchService(
        config=config,
        vault_path=vault,
        kb_runner=demo_ask,
        team_runner=demo_team,
    )


def test_demo_knowledge_answer():
    result = demo_ask(QUESTION)

    assert result["status"] == "success"
    assert result["question"] == QUESTION
    assert "Демонстраційна" in result["answer"]
    assert result["sources"]


def test_demo_team_cases():
    result = demo_team(REQUEST)

    assert result["status"] == "approved"
    assert len(result["test_cases"]) == 4

    for case in result["test_cases"]:
        LensTestCase.model_validate(case)


def test_demo_progress():
    events = []

    result = demo_team(
        REQUEST,
        on_event=events.append,
    )

    assert len(events) == len(DEMO_NODES)
    assert events == result["trace"]

    assert events[0]["node_name"] == "intake"
    assert events[-1]["node_name"] == "publish"


def test_demo_no_api_usage():
    for result in (
        demo_ask(QUESTION),
        demo_team(REQUEST),
    ):
        assert result["llm_calls"] == 0
        assert result["embedding_calls"] == 0
        assert result["tokens"] is None


def test_demo_deterministic():
    assert demo_ask(QUESTION) == demo_ask(QUESTION)
    assert demo_team(REQUEST) == demo_team(REQUEST)


def test_demo_independent_results():
    first = demo_team(REQUEST)

    first["test_cases"][0]["title"] = "Змінено"

    second = demo_team(REQUEST)

    assert second["test_cases"][0]["title"] != (
        "Змінено"
    )


def test_demo_service_without_key(service):
    kb = service.ask(QUESTION)
    team = service.run_team(REQUEST)

    assert kb["mode"] == "demo"
    assert team["mode"] == "demo"

    assert service.metrics()["total_runs"] == 2
    assert service.metrics()["total_llm_calls"] == 0

    assert service.remaining_runs == 18


def test_demo_export(service):
    result = service.run_team(REQUEST)

    data = service.export_csv(
        result["run_id"],
        priority="high",
    )

    assert data.startswith(b"\xef\xbb\xbf")
    assert b"DEMO-TC-001" in data
    assert b"DEMO-TC-002" in data
    assert b"DEMO-TC-003" not in data


def test_demo_save_blocked(service):
    result = service.run_team(REQUEST)

    with pytest.raises(PermissionError):
        service.save_test_suite(
            result["run_id"],
            "Демонстрація",
            confirmed=True,
        )

    assert not (
        service.vault_path / "Inbox"
    ).exists()


def test_demo_rating_and_history(service):
    result = service.ask(QUESTION)

    service.rate(result["run_id"], 1)

    assert service.metrics()["positive_rate"] == 1.0

    assert len(service.history()) == 1

    assert service.history()[0]["mode"] == "demo"

    assert service.storage.history(mode="real") == []
