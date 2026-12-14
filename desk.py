import os
import time
import sqlite3
from contextlib import closing
import httpx
from authlib.integrations.httpx_client import OAuth2Client
from mcp.server.fastmcp import FastMCP

server = FastMCP("OntoFlow")


def local(action, data):
    ticket = data["ticket"]
    with closing(sqlite3.connect(os.getenv("DESK_DB", "desk.sqlite3"))) as db, db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS tickets (id TEXT PRIMARY KEY, request TEXT, team TEXT, priority TEXT, guide TEXT, notified INTEGER DEFAULT 0)"
        )
        if action == "create":
            db.execute(
                "INSERT OR IGNORE INTO tickets(id,request) VALUES(?,?)",
                (ticket, data["request"]),
            )
        row = db.execute(
            "SELECT request,team,priority,guide,notified FROM tickets WHERE id=?",
            (ticket,),
        ).fetchone()
        if not row or (action == "create" and row[0] != data["request"]):
            raise ValueError("Missing ticket or conflicting request ID")
        if action == "assign":
            db.execute(
                "UPDATE tickets SET team=?, priority=? WHERE id=?",
                (data["team"], data["priority"], ticket),
            )
        if action == "note":
            db.execute("UPDATE tickets SET guide=? WHERE id=?", (data["guide"], ticket))
        if action == "notify":
            db.execute("UPDATE tickets SET notified=1 WHERE id=?", (ticket,))
        if action == "status":
            return dict(
                ticket=ticket,
                team=row[1],
                priority=row[2],
                guide=row[3],
                notified=bool(row[4]),
            )
        return dict(ticket=ticket, ok=True)


def remote(action, data):
    base = os.environ["DESK_URL"].rstrip("/")
    token = os.environ["TOKEN_URL"]
    if not all(u.startswith("https://") for u in [base, token]):
        raise ValueError("HTTPS required")
    with OAuth2Client(
        os.environ["CLIENT_ID"], os.environ["CLIENT_SECRET"], timeout=10
    ) as client:
        client.fetch_token(token, grant_type="client_credentials")
        response = client.post(
            base + "/" + action,
            json=data,
            headers={"Idempotency-Key": data["ticket"] + "-" + action},
        )
        response.raise_for_status()
        return response.json()


def execute(action, data):
    if os.getenv("DESK_MODE") != "remote":
        return local(action, data)
    for attempt in range(3):
        try:
            return remote(action, data)
        except httpx.HTTPStatusError as e:
            if (
                e.response.status_code not in (408, 429, 500, 502, 503, 504)
                or attempt == 2
            ):
                raise
        except httpx.TransportError:
            if attempt == 2:
                raise
        time.sleep(0.25 * 2**attempt)


@server.tool()
def create(ticket: str, request: str) -> dict:
    """Open a ticket using a caller-supplied unique ID."""
    return execute("create", locals())


@server.tool()
def assign(ticket: str, team: str, priority: str) -> dict:
    """Set the owner and priority."""
    return execute("assign", locals())


@server.tool()
def note(ticket: str, guide: str) -> dict:
    """Attach the relevant troubleshooting guide."""
    return execute("note", locals())


@server.tool()
def notify(ticket: str) -> dict:
    """Request notification of the assigned team."""
    return execute("notify", locals())


@server.tool()
def status(ticket: str) -> dict:
    """Read the current ticket state."""
    return execute("status", locals())


if __name__ == "__main__":
    server.run(transport="stdio")
