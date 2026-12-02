import re
import time

from agent.loop import MAX_LLM_CALLS, MAX_STEPS, run_agent
from kb.tools import KnowledgeTools
from workbench.retrieval import build_store
from workbench.sources import enrich_sources


MIN_QUESTION_CHARS = 3
MAX_QUESTION_CHARS = 2000


def extract_sources(answer: str, citations) -> list[dict]:
    mentioned = set(
        re.findall(r"\[\[[^\]\n]+\]\]", answer)
    )

    verified = mentioned.intersection(citations)

    return [
        {
            "citation": citation,
            "title": citation[2:-2].split("#", 1)[0],
        }
        for citation in sorted(verified)
    ]


def ask(
    question: str,
    max_steps: int = MAX_STEPS,
    max_llm_calls: int = MAX_LLM_CALLS,
    store_factory=None,
    agent_runner=None,
) -> dict:
    started = time.perf_counter()

    question = question.strip()

    result = {
        "question": question,
        "answer": "",
        "sources": [],
        "available_paths": [],
        "read_paths": [],
        "status": "error",
        "stop_reason": "",
        "steps": 0,
        "llm_calls": 0,
        "embedding_calls": 0,
        "tool_calls": 0,
        "search_calls": 0,
        "read_calls": 0,
        "not_found_count": 0,
        "tokens": None,
        "seconds": 0.0,
        "error": "",
        "trace": [],
    }

    store = None
    before = 0

    try:
        if not MIN_QUESTION_CHARS <= len(question) <= MAX_QUESTION_CHARS:
            result["status"] = "rejected"
            result["stop_reason"] = "invalid_question"
            result["answer"] = (
                "Запитання повинно містити "
                "від 3 до 2000 символів."
            )
            return result

        if max_steps < 1 or max_llm_calls < 1:
            raise ValueError("Invalid execution limits")

        factory = store_factory or build_store
        runner = agent_runner or run_agent

        store, cfg = factory()
        before = store.embedder.calls

        if store.count() == 0:
            raise RuntimeError("Knowledge index is empty")

        tools = KnowledgeTools(
            cfg.vault_path,
            store,
            cfg.top_k,
            cfg.max_distance,
        )

        state = runner(
            question,
            tools=tools,
            max_steps=max_steps,
            max_llm_calls=max_llm_calls,
            verbose=False,
        )

        answer = state.final_answer or ""

        sources = extract_sources(
            answer,
            state.citations,
        )

        sources = enrich_sources(
            sources,
            state.available_paths | state.read_paths,
            cfg.vault_path,
        )

        if state.stop_reason == "finish" and answer.strip():
            status = "success"

            if not sources and state.not_found_count:
                status = "not_found"
            elif not sources:
                status = "unverified"
        else:
            status = "incomplete"

        result.update({
            "answer": answer or "Асистент не сформував відповідь.",
            "sources": sources,
            "available_paths": sorted(state.available_paths),
            "read_paths": sorted(state.read_paths),
            "status": status,
            "stop_reason": state.stop_reason,
            "steps": state.step,
            "llm_calls": state.llm_calls,
            "tool_calls": state.tool_calls,
            "search_calls": state.search_calls,
            "read_calls": state.read_calls,
            "not_found_count": state.not_found_count,
            "trace": state.trace,
        })

    except Exception as error:
        result["status"] = "error"
        result["stop_reason"] = "execution_error"
        result["error"] = type(error).__name__
        result["answer"] = (
            "Не вдалося отримати відповідь. "
            "Перевірте конфігурацію бази знань "
            "та доступність Gemini API."
        )

    finally:
        if store is not None:
            result["embedding_calls"] = max(
                0, store.embedder.calls - before
            )

        result["seconds"] = round(
            time.perf_counter() - started, 3
        )

    return result
