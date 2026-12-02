from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from tests.test_service import (
    QUESTION,
    REQUEST,
    fake_kb,
    fake_team,
)
from workbench.config import WorkbenchConfig
from workbench.service import WorkbenchService


APP_PATH = (
    Path(__file__).resolve().parents[1]
    / "streamlit_app.py"
)

TEAM_BUTTON = (
    "FormSubmitter:team_request_form-"
    "Запустити команду агентів"
)


@pytest.fixture
def service(tmp_path, monkeypatch):
    monkeypatch.setenv(
        "GEMINI_API_KEY",
        "offline-test-key",
    )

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


def start_app(service):
    app = AppTest.from_file(
        str(APP_PATH),
        default_timeout=30,
    )

    app.session_state["service"] = service

    app.run()

    assert len(app.exception) == 0

    return app


@pytest.fixture
def app(service):
    return start_app(service)


def ask_question(app, question=QUESTION):
    app.chat_input(
        key="kb_question"
    ).set_value(question).run()

    assert len(app.exception) == 0

    return app


def submit_team(app, request=REQUEST):
    app.text_area[0].set_value(request)

    app.button(
        key=TEAM_BUTTON
    ).click().run()

    assert len(app.exception) == 0

    return app.session_state.team_run_id


def find_button(app, label):
    return next(
        button
        for button in app.button
        if button.label == label
    )


def find_metric(app, label):
    return next(
        metric
        for metric in app.metric
        if metric.label == label
    )


def test_ui_initialization(app, service):
    assert app.title[0].value == (
        "Lens Testing Workbench"
    )

    assert service.used_runs == 0

    assert service.history() == []

    assert find_metric(
        app,
        "Доступні AI-запуски",
    ).value == "3"


def test_ui_tabs(app):
    assert [tab.label for tab in app.tabs] == [
        "База знань",
        "Команда агентів",
        "Історія та метрики",
    ]


def test_ui_knowledge_question(app, service):
    ask_question(app)

    messages = app.session_state.messages

    assert len(messages) == 2

    assert messages[0]["role"] == "user"
    assert messages[0]["content"] == QUESTION

    result = messages[1]["result"]

    assert messages[1]["role"] == "assistant"
    assert result["status"] == "success"
    assert result["sources"]

    assert any(
        "Canny" in item.value
        for item in app.markdown
    )

    assert service.metrics()["total_runs"] == 1
    assert service.remaining_runs == 2


def test_ui_chat_persistence(app, service):
    ask_question(app)

    messages = list(
        app.session_state.messages
    )

    app.run()

    assert len(app.exception) == 0

    assert app.session_state.messages == messages

    assert service.metrics()["total_runs"] == 1
    assert service.used_runs == 1


def test_ui_clear_chat(app, service):
    ask_question(app)

    app.button(
        key="clear_chat"
    ).click().run()

    assert len(app.exception) == 0

    assert app.session_state.messages == []

    assert service.metrics()["total_runs"] == 1
    assert service.used_runs == 1


def test_ui_team_generation(app, service):
    run_id = submit_team(app)

    assert run_id is not None

    row = service.get_run(run_id)

    assert row["status"] == "approved"

    assert len(
        row["result"]["test_cases"]
    ) == 3

    assert any(
        item.value == "Сформовані тест-кейси"
        for item in app.subheader
    )

    assert any(
        "Відображено 3 із 3" in item.value
        for item in app.caption
    )

    assert service.remaining_runs == 2


def test_ui_reviews(service):
    def reviewed_team(request, on_event=None):
        result = fake_team(
            request,
            on_event=on_event,
        )

        edge_review = {
            "approved": True,
            "issues": [],
            "summary": "EDGE_REVIEW_TEST",
        }

        requirements_review = {
            "approved": True,
            "issues": [],
            "summary": "REQUIREMENTS_REVIEW_TEST",
        }

        result["edge_review"] = edge_review
        result["requirements_review"] = (
            requirements_review
        )

        result["reviews"] = {
            "edge_review": edge_review,
            "requirements_review": requirements_review,
        }

        return result

    service.team_runner = reviewed_team

    app = start_app(service)

    run_id = submit_team(app)

    result = service.get_run(run_id)["result"]

    assert result["edge_review"]["approved"]
    assert result["requirements_review"]["approved"]

    rendered = "\n".join(
        str(item.value)
        for group in (
            app.markdown,
            app.text,
            app.caption,
            app.success,
            app.info,
        )
        for item in group
    )

    assert "EDGE_REVIEW_TEST" in rendered
    assert "REQUIREMENTS_REVIEW_TEST" in rendered


def test_ui_priority_filter(app, service):
    run_id = submit_team(app)

    app.selectbox(
        key=f"priority_{run_id}"
    ).set_value("high").run()

    assert len(app.exception) == 0

    assert any(
        "Відображено 2 із 3" in item.value
        for item in app.caption
    )

    assert service.used_runs == 1


def test_ui_csv_export(app, service):
    run_id = submit_team(app)

    button = next(
        item
        for item in app.get("download_button")
        if item.key == f"csv_{run_id}"
    )

    assert not button.proto.disabled

    app.selectbox(
        key=f"priority_{run_id}"
    ).set_value("low").run()

    assert len(app.exception) == 0

    button = next(
        item
        for item in app.get("download_button")
        if item.key == f"csv_{run_id}"
    )

    assert button.proto.disabled

    assert service.used_runs == 1


def test_ui_save_without_confirmation(app, service):
    run_id = submit_team(app)

    app.text_input[0].set_value(
        "Непідтверджена нотатка"
    )

    find_button(
        app.tabs[1],
        "Зберегти в Obsidian",
    ).click().run()

    assert len(app.exception) == 0

    assert any(
        "підтвердження" in item.value.lower()
        for item in app.warning
    )

    assert not (
        service.vault_path / "Inbox"
    ).exists()

    assert service.get_run(run_id)["saved"] == 0


def test_ui_confirmed_save(app, service):
    run_id = submit_team(app)

    app.text_input[0].set_value(
        "Тестова нотатка"
    )

    app.checkbox[0].check()

    find_button(
        app.tabs[1],
        "Зберегти в Obsidian",
    ).click().run()

    assert len(app.exception) == 0

    row = service.get_run(run_id)

    assert row["saved"] == 1

    assert row["saved_path"] == (
        "Inbox/Тестова нотатка.md"
    )

    note = (
        service.vault_path
        / row["saved_path"]
    )

    assert note.is_file()

    assert "human_confirmed: true" in (
        note.read_text(encoding="utf-8")
    )

    assert any(
        "Збережено:" in item.value
        for item in app.success
    )

    assert service.used_runs == 1


def test_ui_unapproved_result(service):
    def unapproved_team(request, on_event=None):
        result = fake_team(
            request,
            on_event=on_event,
        )

        result["status"] = "needs_revision"
        result["stop_reason"] = "max_drafts"

        return result

    service.team_runner = unapproved_team

    app = start_app(service)

    run_id = submit_team(app)

    assert service.get_run(run_id)["status"] == (
        "needs_revision"
    )

    assert not any(
        button.label == "Зберегти в Obsidian"
        for button in app.button
    )

    assert any(
        "лише схвалені" in item.value
        for item in app.warning
    )

    assert not (
        service.vault_path / "Inbox"
    ).exists()


def test_ui_history_and_metrics(app, service):
    ask_question(app)
    submit_team(app)

    assert find_metric(
        app,
        "Запуски",
    ).value == "2"

    assert find_metric(
        app,
        "Виміряні токени",
    ).value == "1 000"

    assert len(
        app.dataframe[0].value
    ) == 2

    app.selectbox(
        key="history_kind"
    ).set_value("kb").run()

    assert len(app.exception) == 0

    assert len(
        app.dataframe[0].value
    ) == 1

    assert any(
        item.key == "history_export"
        for item in app.get("download_button")
    )

    assert service.used_runs == 2


def test_ui_session_limit(app, service):
    for index in range(3):
        ask_question(
            app,
            f"{QUESTION} Запит {index + 1}",
        )

    assert service.remaining_runs == 0

    assert find_metric(
        app,
        "Доступні AI-запуски",
    ).value == "0"

    assert app.chat_input(
        key="kb_question"
    ).proto.disabled

    assert app.button(
        key=TEAM_BUTTON
    ).disabled

    assert any(
        "Ліміт сесії вичерпано" in item.value
        for item in app.warning
    )

    assert service.metrics()["total_runs"] == 3


def test_ui_missing_api_key(service, monkeypatch):
    monkeypatch.setenv(
        "GEMINI_API_KEY",
        "",
    )

    app = start_app(service)

    assert any(
        "Gemini API не налаштовано" in item.value
        for item in app.warning
    )

    assert app.chat_input(
        key="kb_question"
    ).proto.disabled

    assert app.button(
        key=TEAM_BUTTON
    ).disabled

    assert len(app.tabs) == 3

    assert service.used_runs == 0
    assert service.history() == []


def history_save_button(app, run_id):
    return app.button(
        key=(
            f"FormSubmitter:history_save_form_{run_id}-"
            "Зберегти в Obsidian"
        )
    )


def test_ui_history_save_available(app, service):
    run_id = submit_team(app)

    assert history_save_button(app, run_id) is not None

    assert app.button(
        key=(
            f"FormSubmitter:team_save_form_{run_id}-"
            "Зберегти в Obsidian"
        )
    ) is not None

    assert len(app.exception) == 0


def test_ui_history_save_without_confirmation(service):
    result = service.run_team(REQUEST)
    run_id = result["run_id"]

    app = start_app(service)

    history = app.tabs[2]

    history.text_input[0].set_value(
        "Непідтверджена нотатка з історії"
    )

    history_save_button(app, run_id).click().run()

    assert len(app.exception) == 0

    assert service.get_run(run_id)["saved"] == 0

    assert not (
        service.vault_path / "Inbox"
    ).exists()

    assert any(
        "підтвердження" in item.value.lower()
        for item in app.warning
    )


def test_ui_history_confirmed_save(service):
    result = service.run_team(REQUEST)
    run_id = result["run_id"]

    app = start_app(service)

    used_before = service.used_runs

    history = app.tabs[2]

    history.text_input[0].set_value(
        "Набір з історії"
    )

    history.checkbox[0].check()

    history_save_button(app, run_id).click().run()

    assert len(app.exception) == 0

    row = service.get_run(run_id)

    assert row["saved"] == 1

    assert row["saved_path"] == (
        "Inbox/Набір з історії.md"
    )

    note = service.vault_path / row["saved_path"]

    assert note.is_file()

    assert "human_confirmed: true" in (
        note.read_text(encoding="utf-8")
    )

    assert service.metrics()["saved_runs"] == 1

    assert service.used_runs == used_before


def test_ui_history_saved_result(service):
    result = service.run_team(REQUEST)
    run_id = result["run_id"]

    service.save_test_suite(
        run_id,
        "Раніше збережений набір",
        confirmed=True,
    )

    app = start_app(service)

    assert any(
        "Збережено: Inbox/Раніше збережений набір.md"
        in item.value
        for item in app.success
    )

    assert not any(
        button.label == "Зберегти в Obsidian"
        for button in app.tabs[2].button
    )


def test_ui_history_kb_save_unavailable(service):
    service.ask(QUESTION)

    app = start_app(service)

    assert not any(
        button.label == "Зберегти в Obsidian"
        for button in app.tabs[2].button
    )

    assert len(app.exception) == 0
