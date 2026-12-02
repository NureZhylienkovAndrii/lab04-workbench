from copy import deepcopy

from app.nodes import format_issues, render_report
from tests.fixtures import APPROVE, GOOD, REQUEST


def test_duplicate_ids_are_detected():
    assert format_issues(GOOD) == []

    bad = deepcopy(GOOD)

    bad["test_cases"][1]["id"] = bad["test_cases"][0]["id"]

    issues = format_issues(bad)

    assert any("Повторюваний ідентифікатор" in issue for issue in issues)


def test_report_generation():
    state = {
        "request": REQUEST,
        "test_suite": GOOD,
        "edge_review": APPROVE,
        "requirements_review": APPROVE,
        "drafts": 1,
        "stop_reason": "approved",
        "format_errors": [],
        "feedback": "",
    }

    report = render_report(state)

    assert "Статус: APPROVE" in report
    assert "TC-001" in report
    assert "TC-002" in report
    assert "TC-003" in report
    assert "Перевірка граничних сценаріїв" in report
    assert "Перевірка покриття вимог" in report

    state["stop_reason"] = "max_drafts"

    report = render_report(state)

    assert "Статус: REVISE" in report
    assert "Увага:" in report
