import asyncio
import argparse
import json
from typing import TypedDict
from uuid import uuid4
from langgraph.graph import StateGraph, START, END
from desk import server
from knowledge import identify, route, GUIDES
from search import retrieve


class State(TypedDict, total=False):
    approved_service: str
    request: str
    ticket: str
    service: str
    team: str
    priority: str
    guide: str
    result: str
    failed_step: str
    details: dict


def classify(state):
    request = state["request"].strip()
    service = state.get("approved_service") or identify(request)
    if service not in GUIDES or not request or len(request) > 2000:
        return {"result": "needs_review"}
    return {
        "service": service,
        "request": request,
        "ticket": state.get("ticket") or uuid4().hex,
    }


def enrich(state):
    service = state["service"]
    lookup = state.get("approved_service") or state["request"]
    if retrieve([lookup])[0] != service:
        return {"result": "needs_review"}
    return {**route(service), "guide": GUIDES[service]}


async def invoke(state, name, *fields):
    content = await server.call_tool(
        name, {"ticket": state["ticket"], **{k: state[k] for k in fields}}
    )
    response = json.loads(content[0].text)
    if response["ticket"] != state["ticket"] or (
        name != "status" and response.get("ok") is not True
    ):
        raise ValueError("Unexpected response")
    return response


async def open_ticket(state):
    await invoke(state, "create", "request")
    return {}


async def dispatch(state):
    await invoke(state, "assign", "team", "priority")
    return {}


async def document(state):
    await invoke(state, "note", "guide")
    return {}


async def confirm(state):
    await invoke(state, "notify")
    details = await invoke(state, "status")
    verified = details.get("notified") is True and all(
        details.get(k) == state[k] for k in ("team", "priority", "guide")
    )
    return {"details": details, "result": "completed" if verified else "needs_review"}


def guarded(fn):
    async def run(state):
        try:
            if asyncio.iscoroutinefunction(fn):
                return await fn(state)
            return await asyncio.to_thread(fn, state)
        except Exception as error:
            return {
                "result": "failed",
                "failed_step": fn.__name__,
                "details": {"error": type(error).__name__},
            }

    return run


def build_graph():
    graph = StateGraph(State)
    steps = [classify, enrich, open_ticket, dispatch, document, confirm]
    graph.add_edge(START, "classify")
    for i, fn in enumerate(steps):
        graph.add_node(fn.__name__, guarded(fn))
        if i < len(steps) - 1:
            graph.add_conditional_edges(
                fn.__name__,
                lambda s: "stop" if s.get("result") else "continue",
                {"stop": END, "continue": steps[i + 1].__name__},
            )
        else:
            graph.add_edge(fn.__name__, END)
    return graph.compile()


app = build_graph()
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("request")
    parser.add_argument("--ticket", default="")
    args = parser.parse_args()
    result = asyncio.run(app.ainvoke(vars(args)))
    print(json.dumps(result, indent=2))
    raise SystemExit(1 if result["result"] == "failed" else 0)
