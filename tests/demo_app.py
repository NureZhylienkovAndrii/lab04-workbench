import runpy
from pathlib import Path

import streamlit as st

from workbench.config import WorkbenchConfig
from workbench.demo import demo_ask, demo_team
from workbench.service import WorkbenchService


PROJECT_ROOT = Path(__file__).resolve().parents[1]


if "service" not in st.session_state:
    config = WorkbenchConfig(
        db_path=PROJECT_ROOT / "data/demo.sqlite3",
        max_runs=20,
        demo=True,
    )

    st.session_state.service = WorkbenchService(
        config=config,
        kb_runner=demo_ask,
        team_runner=demo_team,
        demo=True,
    )


runpy.run_path(
    str(PROJECT_ROOT / "streamlit_app.py"),
    run_name="__main__",
)
