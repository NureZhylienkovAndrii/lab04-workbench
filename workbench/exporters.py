import csv
import io
import re

from datetime import datetime, timezone
from pathlib import Path

from app.schemas import TestCase


TEST_CASE_COLUMNS = (
    "ID",
    "Title",
    "Preconditions",
    "Input Data",
    "Steps",
    "Expected Result",
    "Priority",
)

HISTORY_COLUMNS = (
    "id",
    "created",
    "kind",
    "request",
    "status",
    "llm_calls",
    "embedding_calls",
    "tokens",
    "seconds",
    "rating",
    "saved",
    "saved_path",
    "error",
    "mode",
)

PRIORITIES = {
    "high": "High",
    "medium": "Medium",
    "low": "Low",
}


def safe_csv_value(value):
    if value is None:
        return ""

    if isinstance(value, str):
        if value.lstrip().startswith(
            ("=", "+", "-", "@")
        ) or value.startswith(("\t", "\r", "\n")):
            return "'" + value

    return value


def make_csv(columns, rows) -> bytes:
    output = io.StringIO(newline="")

    writer = csv.DictWriter(
        output,
        fieldnames=columns,
        lineterminator="\r\n",
    )

    writer.writeheader()

    for row in rows:
        writer.writerow({
            column: safe_csv_value(row.get(column))
            for column in columns
        })

    return output.getvalue().encode("utf-8-sig")


def filter_test_cases(
    test_cases: list[dict],
    priority: str = "all",
) -> list[dict]:
    if priority not in {"all", *PRIORITIES}:
        raise ValueError("Invalid priority filter")

    cases = [
        TestCase.model_validate(case).model_dump()
        for case in test_cases
    ]

    if priority == "all":
        return cases

    return [
        case
        for case in cases
        if case["priority"] == priority
    ]


def export_test_cases(
    test_cases: list[dict],
    priority: str = "all",
) -> bytes:
    cases = filter_test_cases(
        test_cases,
        priority,
    )

    rows = []

    for case in cases:
        steps = "\n".join(
            f"{index}. {step}"
            for index, step in enumerate(
                case["steps"],
                start=1,
            )
        )

        rows.append({
            "ID": case["id"],
            "Title": case["title"],
            "Preconditions": case["preconditions"],
            "Input Data": case["input_data"],
            "Steps": steps,
            "Expected Result": case["expected_result"],
            "Priority": PRIORITIES[case["priority"]],
        })

    return make_csv(TEST_CASE_COLUMNS, rows)


def export_history(rows: list[dict]) -> bytes:
    return make_csv(HISTORY_COLUMNS, rows)


def validate_note_name(name: str) -> str:
    name = name.strip()

    if name.lower().endswith(".md"):
        name = name[:-3].strip()

    if not name or len(name) > 100:
        raise ValueError("Invalid note name length")

    if name in {".", ".."}:
        raise ValueError("Invalid note name")

    if re.search(r'[<>:"/\\|?*\x00-\x1f]', name):
        raise ValueError("Invalid characters in note name")

    if name.endswith((".", " ")):
        raise ValueError("Invalid note name ending")

    reserved = {
        "CON", "PRN", "AUX", "NUL",
        *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10)),
    }

    if name.split(".")[0].upper() in reserved:
        raise ValueError("Reserved note name")

    return name


def build_note(
    result: dict,
    run_id: int,
) -> str:
    if result.get("status") != "approved":
        raise ValueError("Result is not approved")

    report = result.get("report", "").strip()

    if not report:
        raise ValueError("Empty report")

    if not result.get("test_cases"):
        raise ValueError("Empty test suite")

    created = datetime.now(
        timezone.utc
    ).isoformat(timespec="seconds")

    header = [
        "---",
        "type: test-suite",
        "source: lens-testing-workbench",
        f"run_id: {int(run_id)}",
        f'created: "{created}"',
        "agent_status: approved",
        "human_confirmed: true",
        "tags:",
        "  - testing",
        "  - generated-artifact",
        "  - lens-quality",
        "---",
        "",
    ]

    return "\n".join(header) + "\n" + report + "\n"


def save_note(
    vault_path: Path,
    name: str,
    result: dict,
    run_id: int,
    *,
    confirmed: bool = False,
    mode: str = "real",
) -> str:
    if confirmed is not True:
        raise PermissionError(
            "Human confirmation is required"
        )

    if mode != "real":
        raise PermissionError(
            "Demo results cannot be saved"
        )

    name = validate_note_name(name)

    content = build_note(
        result,
        run_id,
    )

    vault = Path(vault_path).resolve(strict=True)

    if not vault.is_dir():
        raise ValueError("Invalid vault directory")

    inbox = vault / "Inbox"

    if inbox.is_symlink():
        raise ValueError("Symbolic Inbox is not allowed")

    inbox.mkdir(exist_ok=True)

    target = inbox / f"{name}.md"

    if not target.resolve().is_relative_to(vault):
        raise ValueError("Unsafe note path")

    with target.open(
        "x",
        encoding="utf-8",
        newline="\n",
    ) as file:
        file.write(content)

    return target.relative_to(vault).as_posix()
