import asyncio

from app.baseline import build_solo_agent
from app.nodes import format_issues
from run_cli import run_once
from tests.fixtures import APPROVE, GOOD, REQUEST
from tests.scripted import ScriptedLlm


def test_solo_single_call():
    marker = "You are a complete software testing team"

    model = ScriptedLlm(
        model="scripted",
        script={
            marker: [
                {
                    "test_suite": GOOD,
                    "edge_review": APPROVE,
                    "requirements_review": APPROVE,
                }
            ]
        },
    )

    result = asyncio.run(run_once(build_solo_agent(model), REQUEST))

    solo = result["state"]["solo"]

    assert format_issues(solo["test_suite"]) == []
    assert solo["edge_review"]["approved"] is True
    assert solo["requirements_review"]["approved"] is True
    assert model.calls == [marker]
    assert sum(result["llm_calls"].values()) == 1
