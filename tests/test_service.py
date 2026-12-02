import csv
import io
from copy import deepcopy

import pytest

from tests.fixtures import GOOD
from workbench.config import WorkbenchConfig
from workbench.service import (
    SessionLimitError,
    WorkbenchService,
)
from workbench.storage import RunStorage


QUESTION = "Як виявляються подряпини на лінзах?"

REQUEST = (
    "Сформуй тест-кейси для перевірки "
    "виявлення подряпин на оптичних лінзах."
)


def fake_kb(question):
    return {
        "question": question,
        "answer": (
            "Для пошуку кандидатів подряпин "
            "використовуються Canny та HoughLinesP."
        ),
        "status": "success",
        "sources": [
            {
                "title": "Подряпини",
                "citation": "[[Подряпини#Приклад]]",
            }
        ],
        "llm_calls": 3,
        "embedding_calls": 1,
        "tokens": None,
        "seconds": 1.0,
        "error": "",
        "trace": [],
    }


def fake_team(request, on_event=None):
    event = {
        "node_name": "test_designer",
        "label": "Формування тест-кейсів",
        "iteration": 1,
        "partial": False,
        "route": None,
        "t": 0.1,
    }

    if on_event is not None:
        on_event(event)

    return {
        "request": request,
        "status": "approved",
        "stop_reason": "approved",
        "test_cases": deepcopy(GOOD["test_cases"]),
        "assumptions": [],
        "sources": [
            {
                "title": "Подряпини",
                "citation": "[[Подряпини#Приклад]]",
            }
        ],
        "report": (
            "# Набір тест-кейсів\n\n"
            "Перевірка подряпин.\n\n"
            "Джерело: [[Подряпини#Приклад]]"
        ),
        "llm_calls": 3,
        "embedding_calls": 1,
        "tokens": 1000,
        "seconds": 2.0,
        "error": "",
        "trace": [event],
    }


@pytest.fixture
def service(tmp_path):
    vault = tmp_path / "vault"
    vault.mkdir()

    config = WorkbenchConfig(
        db_path=tmp_path / "workbench.sqlite3",
        max_runs=3,
        demo=False,
    )

    return WorkbenchService(
        config=config,
        vault_path=vault,
        kb_runner=fake_kb,
        team_runner=fake_team,
    )


def test_service_initialization(service):
    assert service.mode == "real"
    assert service.remaining_runs == 3
    assert service.metrics()["total_runs"] == 0


def test_ask_and_journal(service):
    result = service.ask(QUESTION)

    assert result["status"] == "success"
    assert result["sources"]
    assert result["run_id"] == 1

    row = service.get_run(result["run_id"])

    assert row["kind"] == "kb"
    assert row["result"]["answer"] == result["answer"]
    assert row["tokens"] is None
    assert service.remaining_runs == 2


def test_team_and_journal(service):
    result = service.run_team(REQUEST)

    assert result["status"] == "approved"
    assert len(result["test_cases"]) == 3

    row = service.get_run(result["run_id"])

    assert row["kind"] == "team"
    assert row["tokens"] == 1000
    assert service.remaining_runs == 2


def test_progress_callback(service):
    events = []

    service.run_team(
        REQUEST,
        on_event=events.append,
    )

    assert len(events) == 1
    assert events[0]["node_name"] == "test_designer"


def test_session_limit(service):
    for _ in range(3):
        service.ask(QUESTION)

    assert service.remaining_runs == 0

    with pytest.raises(SessionLimitError):
        service.run_team(REQUEST)

    assert service.metrics()["total_runs"] == 3


def test_invalid_question(service):
    with pytest.raises(ValueError):
        service.ask("А")

    assert service.remaining_runs == 3
    assert service.history() == []


def test_invalid_team_request(service):
    with pytest.raises(ValueError):
        service.run_team("Тест")

    assert service.remaining_runs == 3


def test_history_and_metrics(service):
    service.ask(QUESTION)
    service.run_team(REQUEST)

    assert len(service.history()) == 2
    assert len(service.history(kind="kb")) == 1

    metrics = service.metrics()

    assert metrics["total_runs"] == 2
    assert metrics["successful_runs"] == 2
    assert metrics["total_llm_calls"] == 6
    assert metrics["total_embedding_calls"] == 2
    assert metrics["measured_token_runs"] == 1
    assert metrics["total_tokens"] == 1000


def test_rating(service):
    result = service.ask(QUESTION)

    row = service.rate(result["run_id"], 1)

    assert row["rating"] == 1
    assert service.metrics()["positive_rate"] == 1.0


def test_invalid_rating(service):
    result = service.ask(QUESTION)

    with pytest.raises(ValueError):
        service.rate(result["run_id"], 2)


def test_unknown_run(service):
    with pytest.raises(KeyError):
        service.get_run(999)


def test_filter_cases(service):
    result = service.run_team(REQUEST)

    cases = service.filter_cases(
        result["run_id"],
        priority="high",
    )

    assert len(cases) == 2
    assert all(
        case["priority"] == "high"
        for case in cases
    )


def test_csv_export(service):
    result = service.run_team(REQUEST)

    data = service.export_csv(
        result["run_id"],
        priority="high",
    )

    rows = list(
        csv.DictReader(
            io.StringIO(
                data.decode("utf-8-sig")
            )
        )
    )

    assert len(rows) == 2
    assert rows[0]["Priority"] == "High"


def test_history_export(service):
    service.ask(QUESTION)
    service.run_team(REQUEST)

    data = service.export_history()

    rows = list(
        csv.DictReader(
            io.StringIO(
                data.decode("utf-8-sig")
            )
        )
    )

    assert len(rows) == 2


def test_kb_result_cannot_export_cases(service):
    result = service.ask(QUESTION)

    with pytest.raises(ValueError):
        service.export_csv(result["run_id"])


def test_save_requires_confirmation(service):
    result = service.run_team(REQUEST)

    with pytest.raises(PermissionError):
        service.save_test_suite(
            result["run_id"],
            "Тест-кейси",
        )

    assert not (service.vault_path / "Inbox").exists()
    assert service.get_run(result["run_id"])["saved"] == 0


def test_confirmed_save(service):
    result = service.run_team(REQUEST)

    path = service.save_test_suite(
        result["run_id"],
        "Тест-кейси",
        confirmed=True,
    )

    assert path == "Inbox/Тест-кейси.md"
    assert (service.vault_path / path).is_file()

    row = service.get_run(result["run_id"])

    assert row["saved"] == 1
    assert row["saved_path"] == path
    assert service.metrics()["saved_rate"] == 1.0


def test_repeated_save_rejected(service):
    result = service.run_team(REQUEST)

    service.save_test_suite(
        result["run_id"],
        "Тест-кейси",
        confirmed=True,
    )

    with pytest.raises(ValueError):
        service.save_test_suite(
            result["run_id"],
            "Інша назва",
            confirmed=True,
        )

    assert not (
        service.vault_path / "Inbox/Інша назва.md"
    ).exists()


def test_existing_note_not_overwritten(service):
    first = service.run_team(REQUEST)
    second = service.run_team(REQUEST)

    path = service.save_test_suite(
        first["run_id"],
        "Тест-кейси",
        confirmed=True,
    )

    note = service.vault_path / path
    original = note.read_bytes()

    with pytest.raises(FileExistsError):
        service.save_test_suite(
            second["run_id"],
            "Тест-кейси",
            confirmed=True,
        )

    assert note.read_bytes() == original
    assert service.get_run(second["run_id"])["saved"] == 0


def test_unapproved_result_cannot_save(service):
    result = fake_team(REQUEST)
    result["status"] = "needs_revision"

    run_id = service.storage.add_run(
        "team",
        REQUEST,
        result,
    )

    with pytest.raises(ValueError):
        service.save_test_suite(
            run_id,
            "Чернетка",
            confirmed=True,
        )


def test_demo_mode_isolation(service):
    real = service.ask(QUESTION)

    demo = WorkbenchService(
        config=service.config,
        storage=service.storage,
        vault_path=service.vault_path,
        kb_runner=fake_kb,
        team_runner=fake_team,
        demo=True,
    )

    result = demo.run_team(REQUEST)

    assert result["mode"] == "demo"
    assert len(demo.history()) == 1
    assert len(service.history()) == 1

    with pytest.raises(PermissionError):
        demo.get_run(real["run_id"])

    with pytest.raises(PermissionError):
        service.get_run(result["run_id"])

    with pytest.raises(PermissionError):
        demo.save_test_suite(
            result["run_id"],
            "Демонстрація",
            confirmed=True,
        )


def test_demo_without_runner(service):
    demo = WorkbenchService(
        config=service.config,
        storage=service.storage,
        demo=True,
    )

    with pytest.raises(RuntimeError):
        demo.ask(QUESTION)

    assert demo.remaining_runs == 3
    assert demo.history() == []


def test_execution_error_logged(service):
    def broken_runner(question):
        raise RuntimeError("Private error details")

    service.kb_runner = broken_runner

    result = service.ask(QUESTION)

    assert result["status"] == "error"
    assert result["error"] == "RuntimeError"
    assert "Private error details" not in str(result)

    assert service.metrics()["error_runs"] == 1
    assert service.remaining_runs == 2


def test_save_compensation(service, monkeypatch):
    result = service.run_team(REQUEST)

    def broken_mark_saved(run_id, path):
        raise RuntimeError("Database failure")

    monkeypatch.setattr(
        service.storage,
        "mark_saved",
        broken_mark_saved,
    )

    with pytest.raises(RuntimeError):
        service.save_test_suite(
            result["run_id"],
            "Тест-кейси",
            confirmed=True,
        )

    assert not (
        service.vault_path / "Inbox/Тест-кейси.md"
    ).exists()

    assert service.get_run(result["run_id"])["saved"] == 0


def test_non_ai_operations_do_not_consume_limit(service):
    result = service.run_team(REQUEST)
    run_id = result["run_id"]

    remaining = service.remaining_runs

    service.history()
    service.metrics()
    service.get_run(run_id)
    service.rate(run_id, 1)
    service.filter_cases(run_id)
    service.export_csv(run_id)
    service.export_history()

    service.save_test_suite(
        run_id,
        "Тест-кейси",
        confirmed=True,
    )

    assert service.remaining_runs == remaining


def test_new_session_has_own_limit(service):
    service.ask(QUESTION)

    another = WorkbenchService(
        config=service.config,
        storage=service.storage,
        kb_runner=fake_kb,
        team_runner=fake_team,
    )

    assert service.remaining_runs == 2
    assert another.remaining_runs == 3
    assert len(another.history()) == 1
