import time
from pathlib import Path
from threading import RLock

from kb.config import load_config
from workbench.config import load_workbench_config
from workbench.storage import RunStorage
from workbench.kb_assistant import ask as ask_knowledge
from workbench.runner import run_team as execute_team
from workbench.exporters import (
    filter_test_cases,
    export_test_cases,
    export_history as build_history_csv,
    save_note,
)


SAVE_LOCK = RLock()


class SessionLimitError(RuntimeError):
    pass


class WorkbenchService:
    def __init__(
        self,
        config=None,
        storage=None,
        vault_path=None,
        kb_runner=None,
        team_runner=None,
        demo=None,
    ):
        self.config = (
            config
            if config is not None
            else load_workbench_config()
        )

        self.storage = (
            storage
            if storage is not None
            else RunStorage(self.config.db_path)
        )

        self.demo = (
            self.config.demo
            if demo is None
            else bool(demo)
        )

        self.mode = "demo" if self.demo else "real"

        self.vault_path = (
            Path(vault_path).resolve()
            if vault_path is not None
            else None
        )

        self.kb_runner = kb_runner
        self.team_runner = team_runner

        if not self.demo:
            self.kb_runner = kb_runner or ask_knowledge
            self.team_runner = team_runner or execute_team

        self.max_runs = self.config.max_runs
        self.used_runs = 0

    @property
    def remaining_runs(self):
        return max(0, self.max_runs - self.used_runs)

    def session_info(self):
        return {
            "mode": self.mode,
            "max_runs": self.max_runs,
            "used_runs": self.used_runs,
            "remaining_runs": self.remaining_runs,
        }

    def _consume_run(self):
        if self.remaining_runs == 0:
            raise SessionLimitError(
                "Ліміт AI-запусків поточної сесії вичерпано."
            )

        self.used_runs += 1

    def _validate_request(self, request, minimum):
        if not isinstance(request, str):
            raise ValueError("Запит повинен бути текстом.")

        request = request.strip()

        if not minimum <= len(request) <= 2000:
            raise ValueError(
                f"Запит повинен містити "
                f"від {minimum} до 2000 символів."
            )

        return request

    def _execute(self, kind, request, runner, **kwargs):
        if runner is None:
            raise RuntimeError(
                "Демонстраційний компонент не налаштовано."
            )

        self._consume_run()

        started = time.perf_counter()

        try:
            result = runner(request, **kwargs)

            if not isinstance(result, dict):
                raise TypeError("Invalid execution result")

            if not result.get("status"):
                raise ValueError("Missing execution status")

        except Exception as error:
            result = {
                "status": "error",
                "stop_reason": "execution_error",
                "error": type(error).__name__,
                "llm_calls": 0,
                "embedding_calls": 0,
                "tokens": None,
                "seconds": round(
                    time.perf_counter() - started, 3
                ),
                "sources": [],
                "trace": [],
            }

            if kind == "kb":
                result["question"] = request
                result["answer"] = (
                    "Не вдалося виконати запит."
                )
            else:
                result["request"] = request
                result["test_cases"] = []
                result["report"] = (
                    "Не вдалося виконати команду агентів."
                )

        run_id = self.storage.add_run(
            kind=kind,
            request=request,
            result=result,
            mode=self.mode,
        )

        return {
            **result,
            "run_id": run_id,
            "kind": kind,
            "mode": self.mode,
        }

    def ask(self, question):
        question = self._validate_request(question, 3)

        return self._execute(
            "kb",
            question,
            self.kb_runner,
        )

    def run_team(self, request, on_event=None):
        request = self._validate_request(request, 15)

        return self._execute(
            "team",
            request,
            self.team_runner,
            on_event=on_event,
        )

    def get_run(self, run_id):
        row = self.storage.get_run(run_id)

        if row is None:
            raise KeyError("Запуск не знайдено.")

        if row["mode"] != self.mode:
            raise PermissionError(
                "Запуск належить до іншого режиму."
            )

        return row

    def history(self, kind=None, limit=100):
        return self.storage.history(
            kind=kind,
            mode=self.mode,
            limit=limit,
        )

    def metrics(self):
        return self.storage.metrics(mode=self.mode)

    def rate(self, run_id, rating):
        self.get_run(run_id)

        if type(rating) is not int or rating not in {0, 1}:
            raise ValueError(
                "Оцінка повинна дорівнювати 0 або 1."
            )

        self.storage.rate(run_id, rating)

        return self.get_run(run_id)

    def _get_team_run(self, run_id):
        row = self.get_run(run_id)

        if row["kind"] != "team":
            raise ValueError(
                "Операція доступна лише для наборів тест-кейсів."
            )

        return row

    def _get_cases(self, run_id):
        row = self._get_team_run(run_id)

        cases = row["result"].get("test_cases") or []

        if not cases:
            raise ValueError(
                "Запуск не містить тест-кейсів."
            )

        return cases

    def filter_cases(self, run_id, priority="all"):
        return filter_test_cases(
            self._get_cases(run_id),
            priority=priority,
        )

    def export_csv(self, run_id, priority="all"):
        return export_test_cases(
            self._get_cases(run_id),
            priority=priority,
        )

    def export_history(self, kind=None):
        return build_history_csv(
            self.history(
                kind=kind,
                limit=None,
            )
        )

    def _resolve_vault(self):
        if self.vault_path is not None:
            return self.vault_path

        return load_config().vault_path.resolve()

    def save_test_suite(
        self,
        run_id,
        name,
        *,
        confirmed=False,
    ):
        if self.demo:
            raise PermissionError(
                "Збереження в Obsidian недоступне "
                "в демонстраційному режимі."
            )

        if confirmed is not True:
            raise PermissionError(
                "Необхідне підтвердження користувача."
            )

        with SAVE_LOCK:
            row = self._get_team_run(run_id)

            if row["status"] != "approved":
                raise ValueError(
                    "Набір тест-кейсів не схвалено агентами."
                )

            if row["saved"]:
                raise ValueError(
                    "Цей результат уже збережено."
                )

            vault = self._resolve_vault()

            relative_path = save_note(
                vault,
                name,
                row["result"],
                run_id,
                confirmed=True,
                mode=self.mode,
            )

            note_path = vault / relative_path

            try:
                self.storage.mark_saved(
                    run_id,
                    relative_path,
                )
            except Exception:
                current = self.storage.get_run(run_id)

                if (
                    current is not None
                    and current["saved"]
                    and current["saved_path"] == relative_path
                ):
                    return relative_path

                try:
                    note_path.unlink(missing_ok=True)
                except OSError as cleanup_error:
                    raise RuntimeError(
                        "Не вдалося узгодити нотатку "
                        "з журналом запусків."
                    ) from cleanup_error

                raise

            return relative_path
