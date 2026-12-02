from dataclasses import dataclass, field
from typing import Any


@dataclass
class AgentState:
    goal: str
    observations: list[str] = field(default_factory=list)
    trace: list[dict[str, Any]] = field(default_factory=list)
    step: int = 0
    llm_calls: int = 0
    tool_calls: int = 0
    search_calls: int = 0
    read_calls: int = 0
    not_found_count: int = 0
    available_paths: set[str] = field(default_factory=set)
    read_paths: set[str] = field(default_factory=set)
    citations: set[str] = field(default_factory=set)
    executed_actions: set[str] = field(default_factory=set)
    finished: bool = False
    final_answer: str | None = None
    stop_reason: str | None = None
