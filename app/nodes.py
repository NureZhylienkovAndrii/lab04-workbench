from google.adk.agents.context import Context
from google.adk.events import Event
from pydantic import ValidationError

from .schemas import Review, TestSuite

MAX_DRAFTS = 3
MIN_TEST_CASES = 3
MAX_TEST_CASES = 8
MIN_REQUEST_CHARS = 15
MAX_REQUEST_CHARS = 2000


def as_text(node_input) -> str:
    if hasattr(node_input, "parts"):
        return "".join(p.text or "" for p in node_input.parts or [])
    return str(node_input or "")


def intake(ctx: Context, node_input) -> Event:
    text = as_text(node_input).strip()

    ctx.state["request"] = text
    ctx.state["drafts"] = 0
    ctx.state["feedback"] = ""
    ctx.state["format_errors"] = []
    ctx.state["test_suite"] = {}
    ctx.state["edge_review"] = {}
    ctx.state["requirements_review"] = {}
    ctx.state["stop_reason"] = ""
    ctx.state["report"] = ""

    if len(text) < MIN_REQUEST_CHARS:
        ctx.state["stop_reason"] = "rejected"
        return Event(
            route="reject", output="Опишіть функціональність щонайменше одним реченням."
        )

    if len(text) > MAX_REQUEST_CHARS:
        ctx.state["stop_reason"] = "rejected"
        return Event(
            route="reject", output=f"Запит перевищує {MAX_REQUEST_CHARS} символів."
        )

    return Event(route="ok", output=text)


def format_issues(data: dict) -> list[str]:
    try:
        suite = TestSuite.model_validate(data)
    except ValidationError as error:
        return [
            f"Некоректне поле: {'.'.join(map(str, item['loc']))}"
            for item in error.errors()
        ]

    issues = []
    cases = suite.test_cases

    if not MIN_TEST_CASES <= len(cases) <= MAX_TEST_CASES:
        issues.append(
            f"Потрібно від {MIN_TEST_CASES} до "
            f"{MAX_TEST_CASES} тест-кейсів, отримано {len(cases)}."
        )

    ids = set()

    for index, case in enumerate(cases, 1):
        case_id = case.id.strip().upper()

        if case_id in ids:
            issues.append(f"Повторюваний ідентифікатор: {case.id}.")

        ids.add(case_id)

        for field in (
            "id",
            "title",
            "preconditions",
            "input_data",
            "expected_result",
        ):
            if not getattr(case, field).strip():
                issues.append(f"Тест-кейс {index}: порожнє поле {field}.")

        if not case.steps or any(not step.strip() for step in case.steps):
            issues.append(f"Тест-кейс {index}: некоректні кроки виконання.")

    return issues


def format_check(ctx: Context, node_input) -> Event:
    ctx.state["drafts"] = ctx.state.get("drafts", 0) + 1

    suite = ctx.state.get("test_suite") or node_input or {}
    issues = format_issues(suite)

    ctx.state["format_errors"] = issues
    ctx.state["edge_review"] = {}
    ctx.state["requirements_review"] = {}

    if issues:
        ctx.state["feedback"] = "Виправ формат: " + "; ".join(issues)

        if ctx.state["drafts"] >= MAX_DRAFTS:
            ctx.state["stop_reason"] = "max_drafts"
            return Event(route="publish", output=suite)

        return Event(route="fix", output=issues)

    return Event(route="ok", output=suite)


def gate(ctx: Context, node_input) -> Event:
    issues = []
    approved = True

    for key, label in (
        ("edge_review", "Граничні сценарії"),
        ("requirements_review", "Покриття вимог"),
    ):
        try:
            review = Review.model_validate(ctx.state.get(key) or {})
        except ValidationError:
            approved = False
            issues.append(f"{label}: некоректна рецензія.")
            continue

        if not review.approved or review.issues or not review.summary.strip():
            approved = False
            comments = [issue.strip() for issue in review.issues if issue.strip()]

            if not comments:
                comments = [review.summary.strip() or "Потрібне доопрацювання."]

            issues.extend(f"{label}: {comment}" for comment in comments)

    if approved and not ctx.state.get("format_errors"):
        ctx.state["feedback"] = ""
        ctx.state["stop_reason"] = "approved"
        return Event(route="publish", output="APPROVE")

    ctx.state["feedback"] = "; ".join(issues)

    if ctx.state.get("drafts", 0) >= MAX_DRAFTS:
        ctx.state["stop_reason"] = "max_drafts"
        return Event(route="publish", output="REVISE")

    return Event(route="revise", output=issues)


def _render_base_report(state: dict) -> str:
    suite = state.get("test_suite") or {}
    stop_reason = state.get("stop_reason", "")
    approved = stop_reason == "approved"
    single_call = stop_reason == "single_call"
    status = "SINGLE_CALL" if single_call else ("APPROVE" if approved else "REVISE")

    lines = [
        "# Набір тест-кейсів",
        "",
        f"Запит: {state.get('request', '')}",
        "",
        "## Результат",
        "",
        f"Статус: {status}",
        f"Кількість чернеток: {state.get('drafts', 0)}",
        f"Причина завершення: {stop_reason}",
        "",
    ]

    if single_call:
        lines.extend(
            [
                "Результат одного агента без незалежного рецензування.",
                "",
            ]
        )
    elif not approved:
        lines.extend(
            [
                "Увага: набір тест-кейсів не пройшов повну перевірку.",
                "",
            ]
        )

    try:
        validated = TestSuite.model_validate(suite)
    except ValidationError:
        lines.append("Чернетка має некоректну структуру.")
    else:
        lines.extend(["## Тест-кейси", ""])

        for case in validated.test_cases:
            lines.extend(
                [
                    f"### {case.id} — {case.title}",
                    "",
                    f"Початкові умови: {case.preconditions}",
                    f"Вхідні дані: {case.input_data}",
                    "",
                    "Кроки виконання:",
                    *[f"{i}. {step}" for i, step in enumerate(case.steps, 1)],
                    "",
                    f"Очікуваний результат: {case.expected_result}",
                    f"Пріоритет: {case.priority}",
                    "",
                ]
            )

        lines.extend(
            [
                "## Припущення та непідтверджені вимоги",
                "",
                *([f"- {item}" for item in validated.assumptions] or ["Відсутні."]),
                "",
            ]
        )

    for key, title in (
        ("edge_review", "Перевірка граничних сценаріїв"),
        ("requirements_review", "Перевірка покриття вимог"),
    ):
        lines.extend([f"## {title}", ""])

        try:
            review = Review.model_validate(state.get(key) or {})
        except ValidationError:
            lines.extend(["Рецензування не завершено.", ""])
            continue

        lines.extend(
            [
                f"Схвалено: {'так' if review.approved else 'ні'}",
                f"Висновок: {review.summary}",
                *[f"- {issue}" for issue in review.issues],
                "",
            ]
        )

    if state.get("format_errors"):
        lines.extend(
            [
                "## Порушення формату",
                "",
                *[f"- {issue}" for issue in state["format_errors"]],
                "",
            ]
        )

    if state.get("feedback"):
        lines.extend(
            [
                "## Невиконані зауваження",
                "",
                state["feedback"],
                "",
            ]
        )

    return "\n".join(lines)



def render_report(state: dict) -> str:
    from workbench.reporting import append_knowledge_report

    report = _render_base_report(state)

    return append_knowledge_report(report, state)


def publish(ctx: Context, node_input) -> Event:
    report = render_report(ctx.state.to_dict())
    ctx.state["report"] = report
    return Event(message=report, output=report)


def reject(ctx: Context, node_input) -> Event:
    message = f"Запит відхилено: {node_input}"
    ctx.state["report"] = message
    return Event(message=message, output=None)
