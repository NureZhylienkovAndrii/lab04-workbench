import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]

load_dotenv(PROJECT_ROOT / ".env")


@dataclass(frozen=True)
class WorkbenchConfig:
    db_path: Path
    max_runs: int
    demo: bool


def load_workbench_config() -> WorkbenchConfig:
    db_path = Path(
        os.getenv(
            "WORKBENCH_DB",
            "./data/workbench.sqlite3",
        )
    ).expanduser()

    if not db_path.is_absolute():
        db_path = PROJECT_ROOT / db_path

    max_runs = int(
        os.getenv("WORKBENCH_MAX_RUNS", "20")
    )

    if max_runs < 1:
        raise ValueError(
            "WORKBENCH_MAX_RUNS must be positive"
        )

    demo_value = os.getenv(
        "WORKBENCH_DEMO",
        "false",
    ).strip().lower()

    if demo_value not in {
        "true", "false", "1", "0", "yes", "no"
    }:
        raise ValueError("Invalid WORKBENCH_DEMO value")

    return WorkbenchConfig(
        db_path=db_path.resolve(),
        max_runs=max_runs,
        demo=demo_value in {"true", "1", "yes"},
    )
