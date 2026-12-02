from .errors import DecisionError


ALLOWED_ACTIONS = {
    "search_knowledge": {"query", "k", "tag"},
    "read_note": {"path"},
    "finish": {"answer"}
}

REQUIRED_ARGUMENTS = {
    "search_knowledge": {"query"},
    "read_note": {"path"},
    "finish": {"answer"}
}


def validate_decision(decision: dict) -> None:
    if not isinstance(decision, dict):
        raise DecisionError("decision must be a JSON object")

    action = decision.get("action")

    if not isinstance(action, str) or action not in ALLOWED_ACTIONS:
        raise DecisionError(f"unknown action: {action!r}")

    arguments = decision.get("arguments")

    if not isinstance(arguments, dict):
        raise DecisionError("arguments must be a JSON object")

    missing = REQUIRED_ARGUMENTS[action] - arguments.keys()

    if missing:
        raise DecisionError(
            f"missing arguments for {action}: {sorted(missing)}"
        )

    unexpected = arguments.keys() - ALLOWED_ACTIONS[action]

    if unexpected:
        raise DecisionError(
            f"unexpected arguments: {sorted(unexpected)}"
        )

    for key, value in arguments.items():
        if key == "k":
            if type(value) is not int or not 1 <= value <= 10:
                raise DecisionError(
                    "k must be an integer between 1 and 10"
                )
        elif not isinstance(value, str) or not value.strip():
            raise DecisionError(
                f"argument {key!r} must be a non-empty string"
            )

    if action == "search_knowledge":
        if len(arguments["query"]) > 2000:
            raise DecisionError("query is too long")

    summary = decision.get("decision_summary")

    if not isinstance(summary, str) or not summary.strip():
        raise DecisionError(
            "decision_summary must be a non-empty string"
        )
