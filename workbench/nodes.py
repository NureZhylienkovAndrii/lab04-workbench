from google.adk.agents.context import Context
from google.adk.events import Event

from workbench.retrieval import retrieve


def retrieve_context(ctx: Context, node_input) -> Event:
    request = ctx.state.get("request", "")

    result = retrieve(request)

    for key, value in result.items():
        ctx.state[key] = value

    return Event(output=result["kb_status"])
