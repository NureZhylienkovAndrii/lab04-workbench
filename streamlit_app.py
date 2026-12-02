import os

import pandas as pd
import streamlit as st

from workbench.service import WorkbenchService
from workbench.ui import (
    KIND_LABELS,
    PRIORITY_LABELS,
    STATUS_LABELS,
    format_number,
    format_percent,
    format_seconds,
    render_rating,
    render_reviews,
    render_run_metrics,
    render_sources,
    render_status,
    render_test_case,
    render_trace,
)


st.set_page_config(
    page_title="Lens Testing Workbench",
    page_icon="🔬",
    layout="wide",
    initial_sidebar_state="expanded",
)


def initialize():
    if "service" not in st.session_state:
        st.session_state.service = WorkbenchService()

    st.session_state.setdefault("messages", [])
    st.session_state.setdefault("team_run_id", None)
    st.session_state.setdefault("save_notice", "")

    return st.session_state.service


def render_sidebar(service):
    with st.sidebar:
        st.title("Lens Workbench")
        st.caption("Версія 1.0.0")

        if service.demo:
            st.info("Демонстраційний режим")
        else:
            st.success("Реальний режим")

        st.divider()

        st.subheader("Поточна сесія")

        info = service.session_info()

        st.metric(
            "Доступні AI-запуски",
            info["remaining_runs"],
        )

        st.progress(
            info["used_runs"] / info["max_runs"]
        )

        st.caption(
            f"Використано {info['used_runs']} "
            f"із {info['max_runs']} запусків"
        )

        if info["remaining_runs"] == 0:
            st.warning("Ліміт сесії вичерпано.")

        st.divider()

        st.markdown("**Призначення системи**")

        st.write(
            "Підтримка тестування програмної системи "
            "контролю якості оптичних лінз."
        )

        st.caption(
            "Етап SDLC: тестування\n\n"
            "Роль: QA Engineer\n\n"
            "Артефакт: CSV-набір тест-кейсів"
        )


def render_chat(service, ai_available):
    st.header("Асистент бази знань")

    st.caption(
        "Запитуйте про дефекти оптичних лінз, "
        "методи обробки зображень та реалізацію системи."
    )

    if st.button(
        "Очистити чат",
        key="clear_chat",
        disabled=not st.session_state.messages,
    ):
        st.session_state.messages = []
        st.rerun()

    if not st.session_state.messages:
        st.info(
            "Приклад запитання: які алгоритми "
            "використовуються для виявлення подряпин "
            "на оптичних лінзах?"
        )

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            if message["role"] == "user":
                st.text(message["content"])
            else:
                result = message["result"]

                st.markdown(result.get("answer", ""))

                render_status(result["status"])
                render_sources(result.get("sources", []))
                render_run_metrics(result)

                render_rating(
                    service,
                    result["run_id"],
                    "chat",
                )

    question = st.chat_input(
        "Введіть запитання до бази знань",
        key="kb_question",
        max_chars=2000,
        disabled=(
            not ai_available
            or service.remaining_runs == 0
        ),
    )

    if question:
        try:
            with st.spinner("Пошук інформації..."):
                result = service.ask(question)

            st.session_state.messages.extend([
                {
                    "role": "user",
                    "content": question,
                },
                {
                    "role": "assistant",
                    "result": result,
                },
            ])

            st.rerun()

        except (ValueError, RuntimeError) as error:
            st.warning(str(error))
        except Exception:
            st.error("Не вдалося виконати запит.")


def render_team(service, ai_available):
    st.header("Команда агентів")

    st.caption(
        "Формування та незалежне рецензування "
        "тест-кейсів із використанням бази знань."
    )

    with st.form("team_request_form"):
        request = st.text_area(
            "Опис завдання тестування",
            placeholder=(
                "Сформуй тест-кейси для перевірки "
                "виявлення подряпин поблизу контуру лінзи..."
            ),
            height=150,
            max_chars=2000,
        )

        submitted = st.form_submit_button(
            "Запустити команду агентів",
            type="primary",
            disabled=(
                not ai_available
                or service.remaining_runs == 0
            ),
        )

    if submitted:
        try:
            with st.status(
                "Виконується мультиагентний процес...",
                expanded=True,
            ) as progress:

                def on_event(event):
                    if event.get("partial"):
                        return

                    label = event.get(
                        "label",
                        "Виконання етапу",
                    )

                    iteration = event.get("iteration", 1)

                    progress.write(
                        f"{label} · ітерація {iteration}"
                    )

                result = service.run_team(
                    request,
                    on_event=on_event,
                )

                success = result["status"] == "approved"

                progress.update(
                    label=STATUS_LABELS.get(
                        result["status"],
                        result["status"],
                    ),
                    state=(
                        "error"
                        if result["status"] == "error"
                        else "complete"
                    ),
                    expanded=not success,
                )

            st.session_state.team_run_id = result["run_id"]
            st.session_state.save_notice = ""

            st.rerun()

        except (ValueError, RuntimeError) as error:
            st.warning(str(error))
        except Exception:
            st.error("Не вдалося виконати команду агентів.")

    run_id = st.session_state.team_run_id

    if run_id is None:
        return

    row = service.get_run(run_id)
    result = row["result"]

    st.divider()
    st.subheader(f"Результат запуску №{run_id}")

    render_status(result["status"])
    render_run_metrics(result)

    st.caption(
        f"Кількість чернеток: {result.get('drafts', 0)}"
    )

    cases = result.get("test_cases") or []

    if cases:
        st.subheader("Сформовані тест-кейси")

        priority = st.selectbox(
            "Фільтр за пріоритетом",
            options=list(PRIORITY_LABELS),
            format_func=PRIORITY_LABELS.get,
            key=f"priority_{run_id}",
            help=(
                "Оберіть пріоритет тест-кейсів. "
                "До CSV потраплять лише тест-кейси, "
                "що відповідають вибраному фільтру."
            ),
        )

        filtered = service.filter_cases(
            run_id,
            priority=priority,
        )

        st.caption(
            f"Відображено {len(filtered)} із {len(cases)}"
        )

        if not filtered:
            st.info("Тест-кейси цього пріоритету відсутні.")

        for case in filtered:
            render_test_case(case)

        st.download_button(
            "Завантажити CSV для TestRail",
            data=service.export_csv(
                run_id,
                priority=priority,
            ),
            file_name=f"test-cases-{run_id}-{priority}.csv",
            mime="text/csv",
            key=f"csv_{run_id}",
            disabled=not filtered,
        )

    assumptions = result.get("assumptions") or []

    if assumptions:
        with st.expander(
            "Припущення та обмеження",
            expanded=True,
        ):
            for assumption in assumptions:
                st.text(f"• {assumption}")

    render_reviews(result)
    render_sources(result.get("sources", []))
    render_trace(result.get("trace", []))

    if result.get("report"):
        with st.expander("Повний звіт"):
            st.markdown(result["report"])

    render_rating(service, run_id, "team")

    render_save_form(service, row, "team")


def render_save_form(service, row, prefix):
    run_id = row["id"]
    cases = row["result"].get("test_cases") or []

    st.divider()
    st.subheader("Збереження в Obsidian")

    if row["saved"]:
        st.success(
            f"Збережено: {row['saved_path']}"
        )
    elif service.demo:
        st.info(
            "Збереження недоступне "
            "в демонстраційному режимі."
        )
    elif row["status"] != "approved" or not cases:
        st.warning(
            "Зберігати можна лише схвалені "
            "непорожні набори тест-кейсів."
        )
    else:
        st.caption(
            "Перевірте тест-кейси перед збереженням. "
            "Схвалення агентами не замінює "
            "перевірку тестувальником."
        )

        with st.form(f"{prefix}_save_form_{run_id}"):
            name = st.text_input(
                "Назва нотатки",
                value=f"Набір тест-кейсів {run_id}",
                max_chars=100,
            )

            confirmed = st.checkbox(
                "Я перевірив результат і підтверджую "
                "збереження до папки Inbox."
            )

            save_submitted = st.form_submit_button(
                "Зберегти в Obsidian"
            )

        if save_submitted:
            try:
                path = service.save_test_suite(
                    run_id,
                    name,
                    confirmed=confirmed,
                )

                st.session_state.save_notice = path
                st.rerun()

            except FileExistsError:
                st.error(
                    "Нотатка з такою назвою вже існує."
                )
            except (ValueError, PermissionError) as error:
                st.warning(str(error))
            except Exception:
                st.error("Не вдалося зберегти нотатку.")


def render_history(service):
    st.header("Історія та метрики")

    st.caption(
        "Операційні показники та результати "
        "попередніх запусків."
    )

    metrics = service.metrics()

    first = st.columns(4)

    first[0].metric(
        "Запуски",
        metrics["total_runs"],
    )

    first[1].metric(
        "Успішні",
        format_percent(metrics["success_rate"]),
    )

    first[2].metric(
        "Середній час",
        format_seconds(metrics["avg_seconds"]),
    )

    first[3].metric(
        "Виклики LLM",
        metrics["total_llm_calls"],
    )

    second = st.columns(4)

    second[0].metric(
        "Виміряні токени",
        format_number(metrics["total_tokens"]),
    )

    second[1].metric(
        "Позитивні оцінки",
        format_percent(metrics["positive_rate"]),
    )

    second[2].metric(
        "Збережені набори",
        metrics["saved_runs"],
    )

    second[3].metric(
        "Частка збережених",
        format_percent(metrics["saved_rate"]),
        help=(
            "Частка збережених наборів серед "
            "схвалених запусків команди агентів."
        ),
    )

    st.caption(
        f"Запусків із виміряними токенами: "
        f"{metrics['measured_token_runs']}. "
        f"Оцінено результатів: {metrics['rated_runs']}."
    )

    st.divider()

    kind = st.selectbox(
        "Тип запуску",
        options=[None, "kb", "team"],
        format_func=lambda value: (
            "Усі запуски"
            if value is None
            else KIND_LABELS[value]
        ),
        key="history_kind",
    )

    rows = service.history(
        kind=kind,
        limit=None,
    )

    if not rows:
        st.info("Історія запусків поки порожня.")
        return

    frame = pd.DataFrame([
        {
            "ID": row["id"],
            "Дата (UTC)": row["created"],
            "Тип": KIND_LABELS.get(row["kind"]),
            "Статус": STATUS_LABELS.get(
                row["status"],
                row["status"],
            ),
            "LLM": row["llm_calls"],
            "Токени": row["tokens"],
            "Час, с": row["seconds"],
            "Оцінка": {
                None: "—",
                0: "Негативна",
                1: "Позитивна",
            }[row["rating"]],
            "Збережено": "Так" if row["saved"] else "Ні",
        }
        for row in rows
    ])

    st.dataframe(
        frame,
        hide_index=True,
        width="stretch",
    )

    st.download_button(
        "Експортувати історію CSV",
        data=service.export_history(kind=kind),
        file_name=f"runs-{service.mode}.csv",
        mime="text/csv",
        key="history_export",
    )

    st.subheader("Перегляд результату")

    run_id = st.selectbox(
        "Оберіть запуск",
        options=[row["id"] for row in rows],
        format_func=lambda value: f"Запуск №{value}",
        key="history_run",
    )

    row = service.get_run(run_id)
    result = row["result"]

    st.markdown("**Початковий запит**")
    st.text(row["request"])

    render_status(row["status"])

    if row["kind"] == "kb":
        st.markdown(result.get("answer", ""))
    else:
        st.markdown(result.get("report", ""))

        if result.get("test_cases"):
            st.download_button(
                "Завантажити набір тест-кейсів",
                data=service.export_csv(run_id),
                file_name=f"test-cases-{run_id}.csv",
                mime="text/csv",
                key=f"history_cases_{run_id}",
            )

    render_sources(result.get("sources", []))
    render_run_metrics(result)
    render_rating(service, run_id, "history")

    if row["kind"] == "team":
        render_save_form(service, row, "history")


def main():
    st.markdown(
        """
        <style>
        .block-container {
            padding-top: 3rem;
            padding-bottom: 2rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    st.title("Lens Testing Workbench")

    st.caption(
        "Робоче місце тестувальника програмної системи "
        "контролю якості оптичних лінз"
    )

    try:
        service = initialize()
    except Exception:
        st.error(
            "Не вдалося ініціалізувати систему. "
            "Перевірте конфігурацію застосунку."
        )
        return

    if service.demo:
        st.info(
            "Демонстраційний режим: використовуються "
            "заздалегідь підготовлені відповіді "
            "та імітація роботи агентів. "
            "Gemini API не викликається. "
            "Запис до Obsidian недоступний."
        )

    ai_available = (
        service.demo
        or bool(os.getenv("GEMINI_API_KEY", "").strip())
    )

    if not ai_available:
        st.warning(
            "Gemini API не налаштовано. "
            "AI-запуски недоступні, але можна "
            "переглядати історію та експортувати результати."
        )

    render_sidebar(service)

    chat, team, history = st.tabs([
        "База знань",
        "Команда агентів",
        "Історія та метрики",
    ])

    with chat:
        render_chat(service, ai_available)

    with team:
        render_team(service, ai_available)

    with history:
        render_history(service)


main()
