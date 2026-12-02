import argparse
import asyncio
import json
from datetime import datetime
from pathlib import Path

from google.genai import types

from workbench.runner import run_once



def main() -> None:
    from google.adk.models import Gemini

    from app.agent import MODEL, build_workflow
    from app.baseline import build_solo_agent
    from app.nodes import format_issues, render_report

    parser = argparse.ArgumentParser()
    parser.add_argument("request")
    parser.add_argument(
        "--mode",
        choices=["team", "solo"],
        default="team",
    )
    args = parser.parse_args()

    model = Gemini(
        model=MODEL,
        retry_options=types.HttpRetryOptions(attempts=3),
    )

    agent = build_workflow(model) if args.mode == "team" else build_solo_agent(model)

    result = asyncio.run(run_once(agent, args.request))

    result["model"] = MODEL
    result["mode"] = args.mode

    state = result["state"]

    if args.mode == "solo":
        solo = state.get("solo") or {}
        errors = format_issues(solo.get("test_suite") or {})

        state = {
            **solo,
            "request": args.request,
            "drafts": 1,
            "stop_reason": "single_call",
            "format_errors": errors,
            "feedback": "",
        }

        state["report"] = render_report(state)
        result["state"] = state

    report = state.get("report", "")

    output = Path("runs")
    output.mkdir(exist_ok=True)

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")

    trace_path = output / f"{args.mode}-{stamp}.json"
    report_path = output / f"{args.mode}-{stamp}.md"

    trace_path.write_text(
        json.dumps(
            result,
            ensure_ascii=False,
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )

    report_path.write_text(
        report,
        encoding="utf-8",
    )

    print(report)

    print("\n========== EXECUTION TRACE ==========")

    for step in result["trace"]:
        print(
            f"{step['t']:>7.3f}s "
            f"{step['author']:<25} "
            f"{step['node']:<25} "
            f"route={step['route']}"
        )

    print("\n========== METRICS ==========")
    print(f"Model: {MODEL}")
    print(f"Drafts: {state.get('drafts', 0)}")
    print(f"Stop reason: {state.get('stop_reason')}")
    print(f"LLM calls: {sum(result['llm_calls'].values())}")
    print(f"Calls by agent: {result['llm_calls']}")
    print(f"Tokens: {sum(result['tokens'].values())}")
    print(f"Time: {result['seconds']} s")
    print(f"Trace: {trace_path}")
    print(f"Report: {report_path}")


if __name__ == "__main__":
    main()
