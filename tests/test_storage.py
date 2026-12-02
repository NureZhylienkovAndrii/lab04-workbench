import sqlite3

import pytest

from workbench.storage import RunStorage


@pytest.fixture
def storage(tmp_path):
    return RunStorage(
        tmp_path / "workbench.sqlite3"
    )


def make_result(**changes):
    result = {
        "status": "approved",
        "llm_calls": 3,
        "embedding_calls": 1,
        "tokens": 1000,
        "seconds": 2.5,
        "report": "Тестовий звіт",
        "error": "",
    }

    result.update(changes)

    return result


def test_database_initialization(storage):
    assert storage.path.is_file()

    with storage.connect() as connection:
        integrity = connection.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0]

    assert integrity == "ok"


def test_add_and_get_run(storage):
    result = make_result()

    run_id = storage.add_run(
        "team",
        "Перевірка контуру лінзи",
        result,
    )

    row = storage.get_run(run_id)

    assert row["kind"] == "team"
    assert row["result"] == result
    assert row["tokens"] == 1000
    assert row["rating"] is None
    assert row["saved"] == 0


def test_unknown_run(storage):
    assert storage.get_run(999) is None


def test_unicode_preservation(storage):
    request = "Виявлення подряпин та сколів"

    run_id = storage.add_run(
        "team",
        request,
        make_result(),
    )

    assert storage.get_run(run_id)["request"] == request


def test_unknown_tokens(storage):
    run_id = storage.add_run(
        "kb",
        "Що таке подряпини?",
        make_result(
            status="success",
            tokens=None,
        ),
    )

    assert storage.get_run(run_id)["tokens"] is None
    assert storage.metrics()["total_tokens"] is None


def test_history_order(storage):
    first = storage.add_run(
        "team", "Перший", make_result()
    )

    second = storage.add_run(
        "team", "Другий", make_result()
    )

    rows = storage.history()

    assert [row["id"] for row in rows] == [
        second, first
    ]


def test_history_filter(storage):
    storage.add_run(
        "kb", "Запитання", make_result()
    )

    storage.add_run(
        "team", "Вимоги", make_result()
    )

    rows = storage.history(kind="kb")

    assert len(rows) == 1
    assert rows[0]["kind"] == "kb"


def test_demo_separation(storage):
    storage.add_run(
        "team",
        "Реальний запуск",
        make_result(),
        mode="real",
    )

    storage.add_run(
        "team",
        "Демонстрація",
        make_result(),
        mode="demo",
    )

    assert len(storage.history()) == 1
    assert len(storage.history(mode="demo")) == 1
    assert len(storage.history(mode=None)) == 2

    assert storage.metrics()["total_runs"] == 1
    assert storage.metrics("demo")["total_runs"] == 1


def test_rating(storage):
    run_id = storage.add_run(
        "team", "Запит", make_result()
    )

    storage.rate(run_id, 1)

    assert storage.get_run(run_id)["rating"] == 1

    storage.rate(run_id, 0)

    assert storage.get_run(run_id)["rating"] == 0


def test_invalid_rating(storage):
    run_id = storage.add_run(
        "team", "Запит", make_result()
    )

    with pytest.raises(ValueError):
        storage.rate(run_id, 5)


def test_mark_saved(storage):
    run_id = storage.add_run(
        "team", "Запит", make_result()
    )

    storage.mark_saved(
        run_id,
        "Inbox/Тест-кейси.md",
    )

    row = storage.get_run(run_id)

    assert row["saved"] == 1
    assert row["saved_path"] == "Inbox/Тест-кейси.md"


def test_cannot_save_unapproved(storage):
    run_id = storage.add_run(
        "team",
        "Запит",
        make_result(status="needs_revision"),
    )

    with pytest.raises(ValueError):
        storage.mark_saved(
            run_id,
            "Inbox/Тест-кейси.md",
        )


def test_cannot_save_demo(storage):
    run_id = storage.add_run(
        "team",
        "Запит",
        make_result(),
        mode="demo",
    )

    with pytest.raises(ValueError):
        storage.mark_saved(
            run_id,
            "Inbox/Тест-кейси.md",
        )


def test_aggregate_metrics(storage):
    first = storage.add_run(
        "team",
        "Перший",
        make_result(),
    )

    second = storage.add_run(
        "kb",
        "Другий",
        make_result(
            status="success",
            tokens=None,
            llm_calls=2,
            seconds=1.5,
        ),
    )

    storage.rate(first, 1)
    storage.rate(second, 0)

    storage.mark_saved(
        first,
        "Inbox/Результат.md",
    )

    metrics = storage.metrics()

    assert metrics["total_runs"] == 2
    assert metrics["successful_runs"] == 2
    assert metrics["total_llm_calls"] == 5
    assert metrics["total_tokens"] == 1000
    assert metrics["measured_token_runs"] == 1
    assert metrics["avg_seconds"] == 2.0
    assert metrics["positive_rate"] == 0.5
    assert metrics["saved_rate"] == 1.0


def test_empty_metrics(storage):
    metrics = storage.metrics()

    assert metrics["total_runs"] == 0
    assert metrics["total_llm_calls"] == 0
    assert metrics["avg_seconds"] is None
    assert metrics["positive_rate"] is None
    assert metrics["saved_rate"] is None


def test_sql_injection_as_data(storage):
    request = "'); DROP TABLE runs; --"

    run_id = storage.add_run(
        "team",
        request,
        make_result(),
    )

    assert storage.get_run(run_id)["request"] == request
    assert storage.metrics()["total_runs"] == 1


def test_invalid_kind(storage):
    with pytest.raises(ValueError):
        storage.add_run(
            "invalid",
            "Запит",
            make_result(),
        )


def test_database_constraints(storage):
    with pytest.raises(sqlite3.IntegrityError):
        storage.add_run(
            "team",
            "Запит",
            make_result(llm_calls=-1),
        )


def test_history_limit(storage):
    for index in range(5):
        storage.add_run(
            "team",
            f"Запит {index}",
            make_result(),
        )

    assert len(storage.history(limit=2)) == 2


def test_persistence(storage):
    run_id = storage.add_run(
        "team",
        "Перевірка збереження",
        make_result(),
    )

    reopened = RunStorage(storage.path)

    assert reopened.get_run(run_id) is not None
