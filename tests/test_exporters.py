import csv
import io

import pytest

from tests.fixtures import GOOD
from workbench.exporters import (
    HISTORY_COLUMNS,
    TEST_CASE_COLUMNS,
    export_history,
    export_test_cases,
    filter_test_cases,
    save_note,
    validate_note_name,
)


def read_csv(data):
    return list(
        csv.DictReader(
            io.StringIO(
                data.decode("utf-8-sig")
            )
        )
    )


def make_result(**changes):
    result = {
        "status": "approved",
        "test_cases": GOOD["test_cases"],
        "report": (
            "# Набір тест-кейсів\n\n"
            "## Тест-кейси\n\n"
            "Перевірка подряпин.\n\n"
            "Джерело: [[Подряпини#Приклад]]"
        ),
    }

    result.update(changes)

    return result


def test_csv_encoding():
    data = export_test_cases(
        GOOD["test_cases"]
    )

    assert data.startswith(b"\xef\xbb\xbf")


def test_csv_columns():
    rows = read_csv(
        export_test_cases(
            GOOD["test_cases"]
        )
    )

    assert tuple(rows[0]) == TEST_CASE_COLUMNS


def test_csv_all_cases():
    rows = read_csv(
        export_test_cases(
            GOOD["test_cases"]
        )
    )

    assert len(rows) == 3
    assert rows[0]["ID"] == "TC-001"
    assert rows[0]["Title"] == "Виявлення подряпини"


def test_csv_high_priority():
    rows = read_csv(
        export_test_cases(
            GOOD["test_cases"],
            priority="high",
        )
    )

    assert len(rows) == 2

    assert all(
        row["Priority"] == "High"
        for row in rows
    )


def test_csv_medium_priority():
    rows = read_csv(
        export_test_cases(
            GOOD["test_cases"],
            priority="medium",
        )
    )

    assert len(rows) == 1
    assert rows[0]["Priority"] == "Medium"


def test_csv_empty_filter():
    rows = read_csv(
        export_test_cases(
            GOOD["test_cases"],
            priority="low",
        )
    )

    assert rows == []


def test_invalid_priority():
    with pytest.raises(ValueError):
        filter_test_cases(
            GOOD["test_cases"],
            "invalid",
        )


def test_csv_multiline_steps():
    rows = read_csv(
        export_test_cases(
            GOOD["test_cases"]
        )
    )

    steps = rows[0]["Steps"].splitlines()

    assert len(steps) == 3
    assert steps[0].startswith("1. ")
    assert steps[2].startswith("3. ")


def test_csv_formula_injection():
    case = {
        **GOOD["test_cases"][0],
        "title": "=1+1",
    }

    rows = read_csv(
        export_test_cases([case])
    )

    assert rows[0]["Title"] == "'=1+1"


def test_history_export():
    rows = read_csv(
        export_history([
            {
                "id": 1,
                "kind": "kb",
                "tokens": None,
                "rating": None,
                "mode": "real",
            }
        ])
    )

    assert tuple(rows[0]) == HISTORY_COLUMNS
    assert rows[0]["id"] == "1"
    assert rows[0]["tokens"] == ""
    assert rows[0]["rating"] == ""


def test_save_confirmed_note(tmp_path):
    path = save_note(
        tmp_path,
        "Тест-кейси",
        make_result(),
        1,
        confirmed=True,
    )

    assert path == "Inbox/Тест-кейси.md"

    text = (tmp_path / path).read_text(
        encoding="utf-8"
    )

    assert "human_confirmed: true" in text
    assert "run_id: 1" in text
    assert "[[Подряпини#Приклад]]" in text


def test_confirmation_required(tmp_path):
    with pytest.raises(PermissionError):
        save_note(
            tmp_path,
            "Тест-кейси",
            make_result(),
            1,
        )

    assert not (tmp_path / "Inbox").exists()


def test_unapproved_note(tmp_path):
    with pytest.raises(ValueError):
        save_note(
            tmp_path,
            "Тест-кейси",
            make_result(status="needs_revision"),
            1,
            confirmed=True,
        )


def test_demo_note_rejected(tmp_path):
    with pytest.raises(PermissionError):
        save_note(
            tmp_path,
            "Тест-кейси",
            make_result(),
            1,
            confirmed=True,
            mode="demo",
        )


def test_note_no_overwrite(tmp_path):
    path = save_note(
        tmp_path,
        "Тест-кейси",
        make_result(),
        1,
        confirmed=True,
    )

    original = (tmp_path / path).read_bytes()

    with pytest.raises(FileExistsError):
        save_note(
            tmp_path,
            "Тест-кейси",
            make_result(report="Новий текст"),
            2,
            confirmed=True,
        )

    assert (tmp_path / path).read_bytes() == original


@pytest.mark.parametrize(
    "name",
    [
        "",
        "../secret",
        "folder/note",
        "folder\\note",
        "CON",
        "NUL.txt",
        "note?",
        "note.",
    ],
)
def test_invalid_note_names(name):
    with pytest.raises(ValueError):
        validate_note_name(name)


def test_note_extension():
    assert validate_note_name(
        "Тест-кейси.md"
    ) == "Тест-кейси"


def test_empty_report(tmp_path):
    with pytest.raises(ValueError):
        save_note(
            tmp_path,
            "Тест-кейси",
            make_result(report=""),
            1,
            confirmed=True,
        )


def test_symbolic_inbox_rejected(tmp_path):
    vault = tmp_path / "vault"
    vault.mkdir()

    outside = tmp_path / "outside"
    outside.mkdir()

    (vault / "Inbox").symlink_to(
        outside,
        target_is_directory=True,
    )

    with pytest.raises(ValueError):
        save_note(
            vault,
            "Тест-кейси",
            make_result(),
            1,
            confirmed=True,
        )

    assert list(outside.iterdir()) == []
