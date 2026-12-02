import json
import re
import time

from collections.abc import Callable
from html import unescape

from kb.tools import KnowledgeTools

from .errors import DecisionError
from .reasoning import get_decision
from .state import AgentState
from .validator import validate_decision

MAX_STEPS = 8
MAX_LLM_CALLS = 8

DecideFn = Callable[[str, list[str], int, int], dict]

CITATION_PATTERN = re.compile(r"\[\[[^\]\n]+\]\]")


def register_search_sources(
    observation: str,
    state: AgentState
) -> None:
    matches = re.findall(
        r'<fragment path="([^"]+)" distance="[^"]+">\n'
        r'Джерело: (\[\[[^\]\n]+\]\])\n',
        observation
    )

    for path, citation in matches:
        state.available_paths.add(unescape(path))
        state.citations.add(unescape(citation))


def register_note_sources(
    observation: str,
    state: AgentState
) -> None:
    match = re.search(
        r'\A<note path="[^"]+">\n'
        r'Назва: [^\n]+\n'
        r'Посилання: (\[\[[^\]\n]+\]\])\n',
        observation
    )

    if match:
        state.citations.add(unescape(match.group(1)))


def execute_action(
    decision: dict,
    state: AgentState,
    tools: KnowledgeTools
) -> str | None:
    action = decision["action"]
    arguments = decision["arguments"]

    if action == "finish":
        if state.search_calls == 0:
            raise DecisionError(
                "search_knowledge must be called before finish"
            )

        answer = arguments["answer"]

        citations = set(
            CITATION_PATTERN.findall(answer)
        )

        unknown = citations - state.citations

        if unknown:
            raise DecisionError(
                f"unknown citations: {sorted(unknown)}"
            )

        state.final_answer = answer
        state.finished = True
        state.stop_reason = "finish"

        return None

    signature = json.dumps(
        {
            "action": action,
            "arguments": arguments
        },
        ensure_ascii=False,
        sort_keys=True
    )

    if signature in state.executed_actions:
        raise DecisionError("duplicate tool action")

    if action == "search_knowledge":
        if state.not_found_count >= 2:
            raise DecisionError(
                "NOT_FOUND retry limit reached; finish now"
            )

        state.tool_calls += 1

        observation = tools.search_knowledge(
            **arguments
        )

        state.search_calls += 1

        if observation.startswith("NOT_FOUND"):
            state.not_found_count += 1
        else:
            register_search_sources(
                observation, state
            )

    elif action == "read_note":
        path = arguments["path"]

        if path not in state.available_paths:
            raise DecisionError(
                "read_note path must originate from search results"
            )

        if path in state.read_paths:
            raise DecisionError("note already read")

        state.tool_calls += 1

        observation = tools.read_note(path)

        state.read_calls += 1
        state.read_paths.add(path)

        register_note_sources(
            observation, state
        )

    else:
        raise DecisionError(
            f"no handler for action {action!r}"
        )

    state.executed_actions.add(signature)

    return observation


def print_step(record: dict) -> None:
    print(f"\nSTEP {record['step']}")
    print(f" ACTION:      {record['action']}")
    print(f" ARGUMENTS:   {record['arguments']}")
    print(f" DECISION:    {record['decision_summary']}")

    if record["observation"] is not None:
        print(f" OBSERVATION: {record['observation']}")

    print(f" TIME:        {record['seconds']} s")


def run_agent(
    goal: str,
    tools: KnowledgeTools,
    decide: DecideFn = get_decision,
    max_steps: int = MAX_STEPS,
    max_llm_calls: int = MAX_LLM_CALLS,
    verbose: bool = True
) -> AgentState:
    if max_steps < 1 or max_llm_calls < 1:
        raise ValueError("Limits must be positive")

    state = AgentState(goal=goal)

    while not state.finished:
        if state.step >= max_steps:
            state.finished = True
            state.stop_reason = "max_steps"
            state.final_answer = (
                f"Агент зупинився: вичерпано ліміт "
                f"кроків ({max_steps})."
            )
            break

        if state.llm_calls >= max_llm_calls:
            state.finished = True
            state.stop_reason = "max_llm_calls"
            state.final_answer = (
                f"Агент зупинився: вичерпано ліміт "
                f"викликів LLM ({max_llm_calls})."
            )
            break

        state.step += 1
        record = {"step": state.step}
        decision = None
        started = time.perf_counter()

        try:
            state.llm_calls += 1

            decision = decide(
                state.goal,
                state.observations,
                state.step,
                min(max_steps, max_llm_calls)
            )

            validate_decision(decision)

            observation = execute_action(
                decision, state, tools
            )

            record.update(
                action=decision["action"],
                arguments=decision["arguments"],
                decision_summary=decision["decision_summary"]
            )

        except (
            DecisionError,
            ValueError,
            FileNotFoundError,
            RuntimeError
        ) as exc:
            observation = f"ERROR: {exc}"

            record.update(
                action="rejected",
                arguments=None,
                decision_summary="",
                rejected=decision
            )

        record["observation"] = observation

        record["seconds"] = round(
            time.perf_counter() - started, 3
        )

        state.trace.append(record)

        if observation is not None:
            state.observations.append(observation)

        if verbose:
            print_step(record)

    return state
