import asyncio
import time
from collections import defaultdict

from google.adk import Workflow
from google.adk.models import Gemini
from google.adk.runners import InMemoryRunner
from google.genai import types

from app.agent import MODEL, build_workflow
from kb.config import load_config
from workbench.sources import enrich_sources


APP_NAME = "app"

MODEL_AGENTS = {
    "test_designer",
    "edge_case_reviewer",
    "requirements_reviewer",
}

NODE_LABELS = {
    "intake": "Перевірка запиту",
    "retrieve_context": "Пошук у базі знань",
    "test_designer": "Формування тест-кейсів",
    "format_check": "Перевірка структури",
    "edge_case_reviewer": "Рецензування граничних сценаріїв",
    "requirements_reviewer": "Перевірка покриття вимог",
    "reviews": "Об'єднання результатів рецензування",
    "gate": "Прийняття рішення",
    "publish": "Формування підсумкового звіту",
    "reject": "Відхилення запиту",
}


def normalize_node(path: str) -> tuple[str, int]:
    node = path.split("/")[-1]
    name, separator, suffix = node.rpartition("@")

    if separator and suffix.isdigit():
        return name, int(suffix)

    return node, 1


async def run_once(
    agent,
    request: str,
    on_event=None,
) -> dict:
    started = time.perf_counter()

    trace = []
    calls = defaultdict(int)
    tokens = defaultdict(int)
    measured_calls = 0
    state = {}
    error = ""
    callback_errors = 0

    try:
        runner = InMemoryRunner(
            agent=agent,
            app_name=APP_NAME,
        )

        session = await runner.session_service.create_session(
            app_name=APP_NAME,
            user_id="student",
        )

        message = types.Content(
            role="user",
            parts=[types.Part(text=request)],
        )

        async for event in runner.run_async(
            user_id="student",
            session_id=session.id,
            new_message=message,
        ):
            text = ""

            if event.content and event.content.parts:
                text = "".join(
                    part.text or ""
                    for part in event.content.parts
                )

            route = (
                event.actions.route
                if event.actions
                else None
            )

            path = (
                event.node_info.path or ""
                if event.node_info
                else ""
            )

            raw_node = path.split("/")[-1]
            node, iteration = normalize_node(path)

            model_author = (
                event.author in MODEL_AGENTS
                if isinstance(agent, Workflow)
                else event.author == agent.name
            )

            from_model = (
                model_author
                and not event.partial
                and (
                    bool(text)
                    or event.usage_metadata is not None
                )
            )

            if from_model:
                calls[event.author] += 1

                if event.usage_metadata is not None:
                    count = (
                        event.usage_metadata.total_token_count
                    )

                    if count is not None:
                        tokens[event.author] += count
                        measured_calls += 1

            item = {
                "t": round(
                    time.perf_counter() - started, 3
                ),
                "author": event.author,
                "node": raw_node,
                "node_name": node,
                "iteration": iteration,
                "label": NODE_LABELS.get(
                    node,
                    node or event.author,
                ),
                "route": route,
                "text": text,
                "partial": bool(event.partial),
                "error_code": event.error_code or "",
            }

            trace.append(item)

            if on_event is not None:
                try:
                    on_event(dict(item))
                except Exception:
                    callback_errors += 1

            if event.error_code:
                error = "ADKEventError"
                break

        session = await runner.session_service.get_session(
            app_name=APP_NAME,
            user_id="student",
            session_id=session.id,
        )

        if session is None:
            raise RuntimeError(
                "Session was not found after execution"
            )

        state = dict(session.state)

    except Exception as exc:
        error = type(exc).__name__

    total_calls = sum(calls.values())

    return {
        "request": request,
        "state": state,
        "trace": trace,
        "llm_calls": dict(calls),
        "tokens": dict(tokens),
        "tokens_complete": (
            measured_calls == total_calls
        ),
        "seconds": round(
            time.perf_counter() - started, 3
        ),
        "error": error,
        "callback_errors": callback_errors,
    }


def normalize_result(raw: dict, vault_path=None) -> dict:
    state = raw.get("state") or {}
    suite = state.get("test_suite") or {}

    if not isinstance(suite, dict):
        suite = {}

    reason = state.get("stop_reason", "")
    error = raw.get("error", "")

    if error:
        status = "error"
    elif reason == "approved":
        status = "approved"
    elif reason == "rejected":
        status = "rejected"
    elif reason == "max_drafts":
        status = "needs_revision"
    else:
        status = "incomplete"

    sources = state.get("kb_sources") or []

    if sources and vault_path is not None:
        sources = enrich_sources(
            sources,
            [
                source["path"]
                for source in sources
                if source.get("path")
            ],
            vault_path,
        )

    calls = raw.get("llm_calls") or {}
    tokens = raw.get("tokens") or {}

    total_tokens = (
        sum(tokens.values())
        if raw.get("tokens_complete")
        else None
    )

    return {
        "request": raw["request"],
        "status": status,
        "stop_reason": reason,
        "test_cases": suite.get("test_cases") or [],
        "assumptions": suite.get("assumptions") or [],
        "edge_review": state.get("edge_review") or {},
        "requirements_review": (
            state.get("requirements_review") or {}
        ),
        "format_errors": state.get("format_errors") or [],
        "feedback": state.get("feedback", ""),
        "sources": sources,
        "kb_status": state.get("kb_status", "not_run"),
        "kb_error": state.get("kb_error", ""),
        "kb_seconds": state.get("kb_seconds", 0.0),
        "drafts": state.get("drafts", 0),
        "llm_calls": sum(calls.values()),
        "calls_by_agent": calls,
        "embedding_calls": state.get("embedding_calls", 0),
        "tokens": total_tokens,
        "tokens_by_agent": tokens,
        "seconds": raw["seconds"],
        "report": state.get("report", ""),
        "trace": raw.get("trace") or [],
        "error": error,
        "callback_errors": raw.get("callback_errors", 0),
    }


async def run_team_async(
    request: str,
    on_event=None,
    model=None,
    vault_path=None,
) -> dict:
    started = time.perf_counter()

    try:
        if model is None:
            model = Gemini(
                model=MODEL,
                retry_options=types.HttpRetryOptions(
                    attempts=3
                ),
            )

        agent = build_workflow(model)

        raw = await run_once(
            agent,
            request,
            on_event=on_event,
        )

    except Exception as exc:
        raw = {
            "request": request,
            "state": {},
            "trace": [],
            "llm_calls": {},
            "tokens": {},
            "tokens_complete": False,
            "seconds": round(
                time.perf_counter() - started, 3
            ),
            "error": type(exc).__name__,
        }

    if vault_path is None:
        try:
            vault_path = load_config().vault_path
        except Exception:
            vault_path = None

    return normalize_result(
        raw,
        vault_path=vault_path,
    )


def run_team(
    request: str,
    on_event=None,
    model=None,
    vault_path=None,
) -> dict:
    return asyncio.run(
        run_team_async(
            request,
            on_event=on_event,
            model=model,
            vault_path=vault_path,
        )
    )
