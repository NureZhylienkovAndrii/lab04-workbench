import json
import sqlite3

from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from workbench.config import load_workbench_config


SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('kb', 'team')),
    request TEXT NOT NULL,
    result TEXT NOT NULL,
    status TEXT NOT NULL,
    llm_calls INTEGER NOT NULL DEFAULT 0 CHECK (llm_calls >= 0),
    embedding_calls INTEGER NOT NULL DEFAULT 0 CHECK (embedding_calls >= 0),
    tokens INTEGER CHECK (tokens >= 0),
    seconds REAL NOT NULL DEFAULT 0 CHECK (seconds >= 0),
    rating INTEGER CHECK (rating IN (0, 1)),
    saved INTEGER NOT NULL DEFAULT 0 CHECK (saved IN (0, 1)),
    saved_path TEXT NOT NULL DEFAULT '',
    error TEXT NOT NULL DEFAULT '',
    mode TEXT NOT NULL CHECK (mode IN ('real', 'demo'))
);

CREATE INDEX IF NOT EXISTS idx_runs_created
ON runs(created);

CREATE INDEX IF NOT EXISTS idx_runs_mode_kind
ON runs(mode, kind);
"""


class RunStorage:
    def __init__(self, path=None):
        self.path = Path(
            path
            if path is not None
            else load_workbench_config().db_path
        ).resolve()

        self.path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.initialize()

    @contextmanager
    def connect(self):
        connection = sqlite3.connect(
            self.path,
            timeout=10,
        )

        connection.row_factory = sqlite3.Row

        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def initialize(self):
        with self.connect() as connection:
            connection.executescript(SCHEMA)

    def add_run(
        self,
        kind: str,
        request: str,
        result: dict,
        mode: str = "real",
    ) -> int:
        if kind not in {"kb", "team"}:
            raise ValueError("Invalid run kind")

        if mode not in {"real", "demo"}:
            raise ValueError("Invalid run mode")

        created = datetime.now(
            timezone.utc
        ).isoformat(timespec="milliseconds")

        payload = json.dumps(
            result,
            ensure_ascii=False,
            allow_nan=False,
        )

        values = (
            created,
            kind,
            request,
            payload,
            result.get("status", "unknown"),
            result.get("llm_calls", 0),
            result.get("embedding_calls", 0),
            result.get("tokens"),
            result.get("seconds", 0.0),
            result.get("error", ""),
            mode,
        )

        with self.connect() as connection:
            cursor = connection.execute(
                "INSERT INTO runs (created, kind, request, result, status, llm_calls, embedding_calls, tokens, seconds, error, mode) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                values,
            )

            return int(cursor.lastrowid)

    def get_run(self, run_id: int) -> dict | None:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM runs WHERE id = ?",
                (run_id,),
            ).fetchone()

        if row is None:
            return None

        result = dict(row)
        result["result"] = json.loads(result["result"])

        return result

    def history(
        self,
        kind=None,
        mode="real",
        limit=100,
    ) -> list[dict]:
        if kind not in {None, "kb", "team"}:
            raise ValueError("Invalid run kind")

        if mode not in {None, "real", "demo"}:
            raise ValueError("Invalid run mode")

        if limit is not None and not 1 <= limit <= 10000:
            raise ValueError("Invalid history limit")

        conditions = []
        parameters = []

        if kind is not None:
            conditions.append("kind = ?")
            parameters.append(kind)

        if mode is not None:
            conditions.append("mode = ?")
            parameters.append(mode)

        query = "SELECT id, created, kind, request, status, llm_calls, embedding_calls, tokens, seconds, rating, saved, saved_path, error, mode FROM runs"

        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        query += " ORDER BY id DESC"

        if limit is not None:
            query += " LIMIT ?"
            parameters.append(limit)

        with self.connect() as connection:
            rows = connection.execute(
                query,
                parameters,
            ).fetchall()

        return [dict(row) for row in rows]

    def rate(self, run_id: int, rating: int):
        if rating not in {0, 1}:
            raise ValueError("Invalid rating")

        with self.connect() as connection:
            cursor = connection.execute(
                "UPDATE runs SET rating = ? WHERE id = ?",
                (rating, run_id),
            )

            if cursor.rowcount != 1:
                raise KeyError("Run not found")

    def mark_saved(self, run_id: int, path: str):
        if not path.strip():
            raise ValueError("Empty saved path")

        with self.connect() as connection:
            cursor = connection.execute(
                "UPDATE runs SET saved = 1, saved_path = ? WHERE id = ? AND kind = 'team' AND mode = 'real' AND status = 'approved' AND saved = 0",
                (path, run_id),
            )

            if cursor.rowcount != 1:
                raise ValueError(
                    "Run is not eligible for saving"
                )

    def metrics(self, mode="real") -> dict:
        if mode not in {"real", "demo"}:
            raise ValueError("Invalid run mode")

        with self.connect() as connection:
            row = connection.execute(
                "SELECT COUNT(*) AS total_runs, COUNT(CASE WHEN kind = 'kb' THEN 1 END) AS kb_runs, COUNT(CASE WHEN kind = 'team' THEN 1 END) AS team_runs, COUNT(CASE WHEN status IN ('success', 'approved') THEN 1 END) AS successful_runs, COUNT(CASE WHEN status = 'error' THEN 1 END) AS error_runs, COALESCE(SUM(llm_calls), 0) AS total_llm_calls, COALESCE(SUM(embedding_calls), 0) AS total_embedding_calls, SUM(tokens) AS total_tokens, COUNT(tokens) AS measured_token_runs, AVG(tokens) AS avg_tokens, AVG(seconds) AS avg_seconds, AVG(llm_calls) AS avg_llm_calls, COUNT(rating) AS rated_runs, COUNT(CASE WHEN rating = 1 THEN 1 END) AS positive_ratings, COUNT(CASE WHEN rating = 0 THEN 1 END) AS negative_ratings, COUNT(CASE WHEN saved = 1 THEN 1 END) AS saved_runs, COUNT(CASE WHEN kind = 'team' AND status = 'approved' THEN 1 END) AS approved_team_runs FROM runs WHERE mode = ?",
                (mode,),
            ).fetchone()

        result = dict(row)

        total = result["total_runs"]
        rated = result["rated_runs"]
        approved = result["approved_team_runs"]

        result["success_rate"] = (
            result["successful_runs"] / total
            if total else None
        )

        result["positive_rate"] = (
            result["positive_ratings"] / rated
            if rated else None
        )

        result["saved_rate"] = (
            result["saved_runs"] / approved
            if approved else None
        )

        return result
