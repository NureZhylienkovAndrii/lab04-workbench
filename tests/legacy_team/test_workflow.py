import asyncio
from copy import deepcopy

from app.agent import build_workflow
from app.nodes import MAX_DRAFTS
from run_cli import run_once
from tests.fixtures import APPROVE, BAD, GOOD, REQUEST, REVISE
from tests.scripted import ScriptedLlm

DESIGNER = "You are a Test Designer"
EDGE = "You are an Edge Case Reviewer"
REQUIREMENTS = "You are a Requirements Reviewer"


def run(script, request=REQUEST):
    model = ScriptedLlm(
        model="scripted",
        script=deepcopy(script),
    )

    result = asyncio.run(run_once(build_workflow(model), request))

    return result, model


def test_approved_on_first_round():
    result, model = run(
        {
            DESIGNER: [GOOD],
            EDGE: [APPROVE],
            REQUIREMENTS: [APPROVE],
        }
    )

    state = result["state"]

    assert state["stop_reason"] == "approved"
    assert state["drafts"] == 1
    assert "Статус: APPROVE" in state["report"]
    assert sorted(model.calls) == sorted([DESIGNER, EDGE, REQUIREMENTS])


def test_revise_loop_then_approve():
    result, model = run(
        {
            DESIGNER: [GOOD, GOOD],
            EDGE: [REVISE, APPROVE],
            REQUIREMENTS: [APPROVE],
        }
    )

    state = result["state"]

    assert state["stop_reason"] == "approved"
    assert state["drafts"] == 2
    assert model.calls.count(DESIGNER) == 2
    assert len(model.calls) == 6


def test_loop_is_bounded():
    result, model = run(
        {
            DESIGNER: [GOOD],
            EDGE: [REVISE],
            REQUIREMENTS: [APPROVE],
        }
    )

    state = result["state"]

    assert state["stop_reason"] == "max_drafts"
    assert state["drafts"] == MAX_DRAFTS
    assert model.calls.count(DESIGNER) == MAX_DRAFTS
    assert len(model.calls) == MAX_DRAFTS * 3
    assert "Статус: REVISE" in state["report"]


def test_bad_format_returns_to_designer():
    result, model = run(
        {
            DESIGNER: [BAD, GOOD],
            EDGE: [APPROVE],
            REQUIREMENTS: [APPROVE],
        }
    )

    state = result["state"]

    assert model.calls[:2] == [DESIGNER, DESIGNER]
    assert len(model.calls) == 4
    assert state["drafts"] == 2
    assert state["stop_reason"] == "approved"


def test_short_request_is_rejected():
    result, model = run({}, request="Лінза")

    assert model.calls == []
    assert result["state"]["drafts"] == 0
    assert result["state"]["stop_reason"] == "rejected"
    assert "Запит відхилено" in result["state"]["report"]


def test_invalid_format_is_bounded():
    result, model = run(
        {
            DESIGNER: [BAD],
        }
    )

    state = result["state"]

    assert state["drafts"] == MAX_DRAFTS
    assert state["stop_reason"] == "max_drafts"
    assert model.calls == [DESIGNER] * MAX_DRAFTS
    assert state["format_errors"]
    assert "Статус: REVISE" in state["report"]
