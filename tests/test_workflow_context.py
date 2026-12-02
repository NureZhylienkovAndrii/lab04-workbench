import asyncio

from app.agent import build_workflow
from run_cli import run_once
from tests.fixtures import REQUEST, GOOD, APPROVE
from tests.scripted import ScriptedLlm
import workbench.nodes


def make_model():
    return ScriptedLlm(
        model="scripted",
        script={
            "You are a Test Designer": [GOOD],
            "You are an Edge Case Reviewer": [APPROVE],
            "You are a Requirements Reviewer": [APPROVE],
        }
    )


def make_context(status="found"):
    found = status == "found"

    return {
        "kb_context": (
            "Для пошуку подряпин використовується Canny."
            if found else ""
        ),
        "kb_sources": [
            {
                "path": "Дефекти/Подряпини.md",
                "title": "Подряпини",
                "heading": "Приклад",
                "citation": "[[Подряпини#Приклад]]",
                "distance": 0.15,
            }
        ] if found else [],
        "kb_status": status,
        "kb_error": (
            "RuntimeError" if status == "error" else ""
        ),
        "kb_seconds": 0.01,
        "embedding_calls": 0,
    }


def execute(monkeypatch, status="found", request=REQUEST):
    calls = []

    def fake_retrieve(query):
        calls.append(query)
        return make_context(status)

    monkeypatch.setattr(
        workbench.nodes,
        "retrieve",
        fake_retrieve,
    )

    model = make_model()

    result = asyncio.run(
        run_once(build_workflow(model), request)
    )

    return result, calls, model


def test_context_in_workflow(monkeypatch):
    result, calls, model = execute(monkeypatch)

    state = result["state"]

    assert state["kb_status"] == "found"
    assert "Canny" in state["kb_context"]
    assert len(state["kb_sources"]) == 1
    assert state["stop_reason"] == "approved"
    assert len(calls) == 1
    assert len(model.calls) == 3


def test_workflow_without_context(monkeypatch):
    result, calls, model = execute(
        monkeypatch, status="not_found"
    )

    state = result["state"]

    assert state["kb_status"] == "not_found"
    assert state["kb_sources"] == []
    assert state["stop_reason"] == "approved"
    assert len(calls) == 1
    assert len(model.calls) == 3


def test_workflow_retrieval_error(monkeypatch):
    result, calls, model = execute(
        monkeypatch, status="error"
    )

    state = result["state"]

    assert state["kb_status"] == "error"
    assert state["kb_error"] == "RuntimeError"
    assert state["stop_reason"] == "approved"
    assert len(calls) == 1
    assert len(model.calls) == 3


def test_invalid_request_skips_retrieval(monkeypatch):
    result, calls, model = execute(
        monkeypatch, request="Тест"
    )

    assert result["state"]["stop_reason"] == "rejected"
    assert calls == []
    assert len(model.calls) == 0


def test_report_contains_sources(monkeypatch):
    result, _, _ = execute(monkeypatch)

    report = result["state"]["report"]

    assert "Використання бази знань" in report
    assert "[[Подряпини#Приклад]]" in report
    assert "0.150000" in report
