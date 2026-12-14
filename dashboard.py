import asyncio
import os
from time import perf_counter
import streamlit as st

st.set_page_config(page_title="OntoFlow AI", page_icon="◈", layout="wide")
from advisor import suggest
from knowledge import GUIDES, route, GRAPH, QUERIES
from workflow import app

st.markdown(
    """<style>
.block-container{max-width:1190px;padding-top:3.2rem}
h1,h2,h3{letter-spacing:-.035em}
[data-testid="stMetricValue"]{font-size:1.55rem}
[data-testid="stSidebar"]{background:#102c36}
[data-testid="stSidebar"] *{color:#e3f5ef}
</style>""",
    unsafe_allow_html=True,
)
ss = st.session_state
ss.setdefault("runs", [])
ss.setdefault("draft", "My VPN stopped working after an update")
with st.sidebar:
    st.title("◈ OntoFlow")
    st.caption("ENTERPRISE SERVICE DESK")
    st.divider()
    st.subheader("Session activity")
    st.metric("Verified tickets", sum(r["result"] == "completed" for r in ss.runs))
    st.metric("Needs attention", sum(r["result"] != "completed" for r in ss.runs))
    st.divider()
    st.subheader("Knowledge graph")
    st.write(f"{len(GUIDES)} services · {len(GRAPH)} triples")
    st.write(f"{len(QUERIES)} SPARQL queries")
    st.caption("SQLite · simulated notifications")
if os.getenv("DESK_MODE") == "remote":
    st.error("This dashboard is local only. Set DESK_MODE to local and restart.")
    st.stop()

st.caption("OPERATIONS   /   SERVICE DESK")
st.title("Request routing")
new, history, catalog = st.tabs(["New request", "Session history", "Service catalog"])


def reset():
    ss.pop("preview", None)
    ss.pop("last", None)
    ss.pop("selection", None)


def sample(value):
    reset()
    ss.draft = value


async def execute(payload, progress):
    state = dict(payload)
    trace = []
    start = perf_counter()
    async for event in app.astream(payload, stream_mode="updates"):
        for node, values in event.items():
            state.update(values or {})
            trace.append(node.replace("_", " ").capitalize())
            progress.progress(len(trace) / 6, text="  →  ".join(trace))
    return dict(state, steps=trace, elapsed=round((perf_counter() - start) * 1000))


with new:
    left, right = st.columns([1.15, 1], gap="large")
    with left:
        st.subheader("Describe the issue")
        st.text_area(
            "Support request",
            key="draft",
            height=140,
            max_chars=2000,
            on_change=reset,
            label_visibility="collapsed",
        )
        cols = st.columns(3)
        for col, (label, value) in zip(
            cols,
            [
                ("Payroll", "My payslip is missing"),
                ("Hardware", "Laptop won't charge"),
                ("Ambiguous", "VPN and email are down"),
            ],
        ):
            col.button(label, on_click=sample, args=(value,), use_container_width=True)
        available = bool(os.getenv("GROQ_API_KEY"))
        ai = st.toggle(
            "Use Groq classification", disabled=not available, on_change=reset
        )
        st.caption(
            "Analysis sends the request and sample catalog to Groq."
            if ai
            else "Local analysis · Set GROQ_API_KEY before launch to enable Groq."
            if not available
            else "Analysis stays on this computer."
        )
        if st.button(
            "Analyze request",
            type="primary",
            disabled=not ss.draft.strip(),
            use_container_width=True,
        ):
            reset()
            with st.spinner("Checking the service catalog…"):
                ss.preview = suggest(ss.draft.strip(), ai)
    with right:
        with st.container(border=True):
            st.subheader("Routing preview")
            if "preview" in ss:
                proposed, source = ss.preview
                st.caption(source)
                options = sorted(GUIDES)
                selected = st.selectbox(
                    "Confirm service",
                    options,
                    index=options.index(proposed) if proposed else None,
                    key="selection",
                    placeholder="Choose one service",
                )
                if selected:
                    info = route(selected)
                    a, b = st.columns(2)
                    a.metric("Owner", info["team"])
                    b.metric("Priority", info["priority"].title())
                    st.write(GUIDES[selected])
                    if st.button(
                        "Create local ticket", type="primary", use_container_width=True
                    ):
                        output = asyncio.run(
                            execute(
                                dict(
                                    request=ss.draft.strip(), approved_service=selected
                                ),
                                st.empty(),
                            )
                        )
                        ss.runs.insert(0, output)
                        ss.last = output
                        del ss.preview
                        st.rerun()
                else:
                    st.warning(
                        "Choose a service before creating a ticket. Split unrelated issues into separate requests."
                    )
            elif "last" in ss:
                r = ss.last
                if r["result"] == "completed":
                    st.success("Ticket verified · " + r["team"])
                else:
                    st.warning(
                        "Review required · " + r.get("failed_step", "verification")
                    )
                st.code(r.get("ticket", "No ticket ID"))
                st.write(r.get("guide", ""))
            else:
                st.write(
                    "Analyze a request to see its suggested owner, priority and troubleshooting guide."
                )
    st.divider()
    last = ss.get("last", {})
    st.subheader("Workflow execution")
    for i, (col, label) in enumerate(
        zip(
            st.columns(6),
            ["Classify", "Enrich", "Open ticket", "Dispatch", "Document", "Confirm"],
        )
    ):
        reached = i < len(last.get("steps", []))
        attention = (
            reached and i == len(last["steps"]) - 1 and last["result"] != "completed"
        )
        col.markdown(
            ("🟠" if attention else "🟢" if reached else "○") + f"  **{label}**"
        )
    if last:
        st.caption(f"{len(last['steps'])} of 6 steps reached · {last['elapsed']} ms")
with history:
    if not ss.runs:
        st.info("Tickets created during this session will appear here.")
    for run in ss.runs:
        with st.expander(
            f"{run.get('service', 'Review')} · {run['result']} · {run.get('ticket', '')}"
        ):
            st.json(run)
with catalog:
    st.dataframe(
        [dict(service=s, **route(s), guide=g) for s, g in sorted(GUIDES.items())],
        hide_index=True,
        use_container_width=True,
    )
