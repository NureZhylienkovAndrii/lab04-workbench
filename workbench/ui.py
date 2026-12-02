import streamlit as st


STATUS_LABELS = {
    "success": "Успішно",
    "approved": "Схвалено агентами",
    "needs_revision": "Потребує доопрацювання",
    "not_found": "Інформацію не знайдено",
    "unverified": "Непідтверджена відповідь",
    "incomplete": "Виконання не завершено",
    "rejected": "Запит відхилено",
    "error": "Помилка",
}


PRIORITY_LABELS = {
    "all": "Усі пріоритети",
    "high": "Високий",
    "medium": "Середній",
    "low": "Низький",
}


KIND_LABELS = {
    "kb": "База знань",
    "team": "Команда агентів",
}


def format_number(value):
    if value is None:
        return "—"

    return f"{value:,}".replace(",", " ")


def format_seconds(value):
    if value is None:
        return "—"

    return f"{value:.2f} с"


def format_percent(value):
    if value is None:
        return "—"

    return f"{value * 100:.1f}%"


def render_status(status):
    label = STATUS_LABELS.get(status, status)

    if status in {"success", "approved"}:
        st.success(label)
    elif status == "error":
        st.error(label)
    else:
        st.warning(label)


def render_sources(sources):
    if not sources:
        st.caption("Підтверджені джерела відсутні.")
        return

    with st.expander(
        f"Джерела бази знань ({len(sources)})",
        expanded=True,
    ):
        for source in sources:
            citation = source.get(
                "citation",
                source.get("title", "Джерело"),
            )

            st.text(citation)

            if source.get("path"):
                st.caption(source["path"])

            if source.get("distance") is not None:
                st.caption(
                    f"Відстань: {source['distance']:.4f}"
                )

            uri = source.get("uri")

            if uri and uri.startswith("obsidian://open?"):
                st.markdown(
                    f"[Відкрити в Obsidian]({uri})"
                )


def render_run_metrics(result):
    columns = st.columns(4)

    columns[0].metric(
        "Виклики LLM",
        format_number(result.get("llm_calls")),
    )

    columns[1].metric(
        "Ембединги",
        format_number(result.get("embedding_calls")),
    )

    columns[2].metric(
        "Токени",
        format_number(result.get("tokens")),
    )

    columns[3].metric(
        "Час",
        format_seconds(result.get("seconds")),
    )

    if result.get("tokens") is None:
        st.caption(
            "Кількість токенів для цього запуску "
            "не вимірювалася або недоступна."
        )


def render_rating(service, run_id, prefix):
    row = service.get_run(run_id)

    st.caption("Оцініть корисність результату")

    selected = st.feedback(
        "thumbs",
        key=f"{prefix}_rating_{run_id}",
        default=row["rating"],
    )

    if selected is not None and selected != row["rating"]:
        service.rate(run_id, selected)

    if selected is not None:
        st.caption("Оцінку збережено.")


def render_test_case(case):
    priority = PRIORITY_LABELS.get(
        case.get("priority"),
        case.get("priority", "—"),
    )

    title = (
        f"{case.get('id', '—')} — "
        f"{case.get('title', 'Без назви')}"
    )

    with st.expander(title):
        st.caption(f"Пріоритет: {priority}")

        st.markdown("**Початкові умови**")
        st.text(case.get("preconditions", "—"))

        st.markdown("**Вхідні дані**")
        st.text(case.get("input_data", "—"))

        st.markdown("**Кроки виконання**")

        for index, step in enumerate(
            case.get("steps", []),
            start=1,
        ):
            st.text(f"{index}. {step}")

        st.markdown("**Очікуваний результат**")
        st.text(case.get("expected_result", "—"))


def render_reviews(result):
    with st.expander("Результати рецензування"):
        for key, title in (
            (
                "edge_review",
                "Рецензент граничних сценаріїв",
            ),
            (
                "requirements_review",
                "Рецензент покриття вимог",
            ),
        ):
            st.markdown(f"**{title}**")

            review = result.get(key) or {}

            if not review:
                st.caption("Результат відсутній.")
                continue

            if review.get("approved"):
                st.success("Схвалено")
            else:
                st.warning("Потребує доопрацювання")

            st.text(review.get("summary", ""))

            for issue in review.get("issues", []):
                st.text(f"• {issue}")


def render_trace(trace):
    if not trace:
        return

    with st.expander("Журнал виконання"):
        for event in trace:
            label = (
                event.get("label")
                or event.get("node_name")
                or event.get("author")
                or "Подія"
            )

            iteration = event.get("iteration", 1)
            elapsed = event.get("t")

            line = f"{label} · ітерація {iteration}"

            if elapsed is not None:
                line += f" · {elapsed:.3f} с"

            if event.get("route"):
                line += f" · {event['route']}"

            st.text(line)
