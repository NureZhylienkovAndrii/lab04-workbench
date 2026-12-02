from copy import deepcopy

import pytest

from tests.fixtures import (
    APPROVE,
    GOOD,
    REQUEST,
    REVISE,
)
from tests.scripted import ScriptedLlm

from workbench.runner import (
    normalize_node,
    normalize_result,
    run_team,
)


@pytest.fixture
def vault(tmp_path, monkeypatch):
    folder = tmp_path / "Дефекти"
    folder.mkdir()

    note = folder / "Подряпини.md"

    note.write_text(
        "# Подряпини\n\n## Опис\n\nТестовий контекст.",
        encoding="utf-8",
    )

    def fake_retrieve(request):
        return {
            "kb_context": "Тестовий контекст бази знань.",
            "kb_sources": [
                {
                    "path": "Дефекти/Подряпини.md",
                    "title": "Подряпини",
                    "heading": "Опис",
                    "citation": "[[Подряпини#Опис]]",
                    "distance": 0.15,
                }
            ],
            "kb_status": "found",
            "kb_error": "",
            "kb_seconds": 0.001,
            "embedding_calls": 1,
        }

    monkeypatch.setattr(
        "workbench.nodes.retrieve",
        fake_retrieve,
    )

    return tmp_path


def make_model(revise=False):
    edge_replies = (
        [REVISE, APPROVE]
        if revise
        else [APPROVE]
    )

    return ScriptedLlm(
        model="scripted",
        script=deepcopy({
            "You are a Test Designer": [GOOD],
            "You are an Edge Case Reviewer": edge_replies,
            "You are a Requirements Reviewer": [APPROVE],
        }),
    )


def test_successful_team_run(vault):
    result = run_team(
        REQUEST,
        model=make_model(),
        vault_path=vault,
    )

    assert result["status"] == "approved"
    assert result["drafts"] == 1
    assert len(result["test_cases"]) == 3
    assert result["report"]
    assert result["error"] == ""


def test_progress_callback(vault):
    events = []

    result = run_team(
        REQUEST,
        on_event=events.append,
        model=make_model(),
        vault_path=vault,
    )

    assert events
    assert events == result["trace"]
    assert result["callback_errors"] == 0


def test_node_sequence(vault):
    result = run_team(
        REQUEST,
        model=make_model(),
        vault_path=vault,
    )

    nodes = [
        event["node_name"]
        for event in result["trace"]
    ]

    assert nodes.index("intake") < nodes.index(
        "retrieve_context"
    )

    assert nodes.index("retrieve_context") < nodes.index(
        "test_designer"
    )

    assert nodes.index("test_designer") < nodes.index(
        "format_check"
    )

    assert nodes.index("edge_case_reviewer") < nodes.index(
        "gate"
    )

    assert nodes.index("requirements_reviewer") < nodes.index(
        "gate"
    )

    assert nodes.index("gate") < nodes.index("publish")


def test_revision_loop(vault):
    result = run_team(
        REQUEST,
        model=make_model(revise=True),
        vault_path=vault,
    )

    assert result["status"] == "approved"
    assert result["drafts"] == 2
    assert result["llm_calls"] == 6

    designer_events = [
        event
        for event in result["trace"]
        if event["node_name"] == "test_designer"
    ]

    assert len(designer_events) == 2


def test_rejected_request(vault):
    model = make_model()

    result = run_team(
        "Hi",
        model=model,
        vault_path=vault,
    )

    assert result["status"] == "rejected"
    assert result["llm_calls"] == 0
    assert result["embedding_calls"] == 0
    assert result["test_cases"] == []
    assert model.calls == []


def test_execution_metrics(vault):
    result = run_team(
        REQUEST,
        model=make_model(),
        vault_path=vault,
    )

    assert result["llm_calls"] == 3
    assert result["embedding_calls"] == 1
    assert result["tokens"] is None
    assert result["seconds"] >= 0

    assert result["calls_by_agent"] == {
        "test_designer": 1,
        "edge_case_reviewer": 1,
        "requirements_reviewer": 1,
    }


def test_source_links(vault):
    result = run_team(
        REQUEST,
        model=make_model(),
        vault_path=vault,
    )

    assert result["kb_status"] == "found"
    assert len(result["sources"]) == 1

    source = result["sources"][0]

    assert source["citation"] == "[[Подряпини#Опис]]"
    assert source["uri"].startswith("obsidian://open?")


def test_workflow_error(vault):
    model = ScriptedLlm(
        model="scripted",
        script={},
    )

    result = run_team(
        REQUEST,
        model=model,
        vault_path=vault,
    )

    assert result["status"] == "error"
    assert result["error"]


def test_callback_error(vault):
    def broken_callback(event):
        raise RuntimeError("Callback unavailable")

    result = run_team(
        REQUEST,
        on_event=broken_callback,
        model=make_model(),
        vault_path=vault,
    )

    assert result["status"] == "approved"
    assert result["callback_errors"] > 0


def test_node_normalization():
    assert normalize_node(
        "lens_testing_team/test_designer@2"
    ) == ("test_designer", 2)

    assert normalize_node(
        "publish"
    ) == ("publish", 1)


def test_complete_token_metrics():
    raw = {
        "request": REQUEST,
        "state": {"stop_reason": "approved"},
        "llm_calls": {
            "test_designer": 1,
            "edge_case_reviewer": 1,
            "requirements_reviewer": 1,
        },
        "tokens": {
            "test_designer": 100,
            "edge_case_reviewer": 200,
            "requirements_reviewer": 300,
        },
        "tokens_complete": True,
        "seconds": 1.5,
    }

    result = normalize_result(raw)

    assert result["tokens"] == 600
    assert result["llm_calls"] == 3


def test_incomplete_token_metrics():
    raw = {
        "request": REQUEST,
        "state": {"stop_reason": "approved"},
        "llm_calls": {
            "test_designer": 1,
            "edge_case_reviewer": 1,
        },
        "tokens": {
            "test_designer": 100,
        },
        "tokens_complete": False,
        "seconds": 1.5,
    }

    result = normalize_result(raw)

    assert result["tokens"] is None
    assert result["llm_calls"] == 2
