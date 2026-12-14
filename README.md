# OntoFlow AI

A Python 3.12 service desk prototype with offline routing and optional Groq suggestions.

## Streamlit dashboard

After installing the dependencies listed below, run this from the project folder.

```powershell
$env:DESK_MODE = "local"
.venv\Scripts\python -m streamlit run dashboard.py
```

Open http://127.0.0.1:8501 and select Analyze request. Confirm or correct the suggestion, then choose Create local ticket. Your confirmed service drives the guide lookup and assignment. Session history resets on refresh. SQLite records persist. The CLI still matches the original wording automatically.

To enable Groq, stop Streamlit with Ctrl+C and set the key in the same PowerShell session before restarting.

```powershell
$env:GROQ_API_KEY = [System.Net.NetworkCredential]::new("", (Read-Host "Groq API key" -AsSecureString)).Password
.venv\Scripts\python -m streamlit run dashboard.py
```

Enable the Groq toggle before analysis. This sends the request and sample guide catalog to Groq. Use synthetic examples. GROQ_MODEL overrides the default openai/gpt-oss-120b. An unavailable provider falls back to local matching. An unknown prediction requires manual selection. The dashboard only supports local tickets.

## Run in PowerShell

From the project folder, skip the first two commands if the environment is already installed.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
$env:DESK_MODE = "local"
.venv\Scripts\python workflow.py "VPN unavailable"
.venv\Scripts\python workflow.py "VPN and email are down"
.venv\Scripts\python knowledge.py workload
.venv\Scripts\python search.py
.venv\Scripts\python -m pytest -q
```

The first example creates a high-priority Network ticket in desk.sqlite3. Local notification sets a database flag. The second example returns needs_review without creating a ticket.

## How a request moves through LangGraph

1. classify matches aliases in the ontology. Unknown, ambiguous and oversized requests stop for review.
2. enrich checks ChromaDB's top guide against the alias match and uses SPARQL for ownership and priority.
3. open_ticket creates a record with a unique ID.
4. dispatch sets team and priority.
5. document attaches the service guide.
6. confirm requests notification and verifies the stored fields.

Failures report the failed step and exception class. Earlier writes can persist. Retry the same request with --ticket followed by its original ID. Use a fresh ID for a different request. Local data is plaintext, so use synthetic examples.

## Evaluation

catalog.py regenerates enterprise.ttl and golden.json together. Review changes to both before accepting a new baseline. knowledge.py contains 16 named SPARQL queries. search.py times batched top-1 retrieval after indexing. These sparse embeddings use vocabulary overlap. The 100 synthetic cases share aliases with the catalog and cannot establish accuracy on real support tickets.

| Correct out of 100 in the local run | Whole document | Sentence | Six-word window with two-word overlap |
|---|---:|---:|---:|
| Word TF-IDF (workflow uses whole documents) | 100 | 100 | 100 |
| Character TF-IDF | 100 | 100 | 99 |
| Binary word counts | 99 | 100 | 96 |

GitHub Actions runs the tests and benchmark on push and pull request. The benchmark reports scores without enforcing a minimum.

## Optional integration

The workflow calls FastMCP in-process. For a separate stdio MCP client, configure the absolute path to the virtual environment's Python executable and pass the absolute path to desk.py as its argument. Set DESK_DB to an absolute SQLite path to share local state across working directories.

Remote mode sends real requests. Only enable it with a trusted compatible API. Set DESK_MODE to remote and supply DESK_URL, TOKEN_URL, CLIENT_ID and CLIENT_SECRET through the process environment. OAuth 2.0 client credentials authenticate outbound HTTPS requests. The stdio server itself relies on local process access.

The adapter POSTs JSON to these paths under DESK_URL.

| Path | Fields |
|---|---|
| /create | ticket, request |
| /assign | ticket, team, priority |
| /note | ticket, guide |
| /notify | ticket |
| /status | ticket |

Writes must return ticket and boolean ok. Status must return ticket, team, priority, guide and boolean notified. The API must honor Idempotency-Key for writes and return fresh reads for status. Transport errors and selected transient HTTP errors get up to three attempts. OAuth and retry tests use mocks. A vendor-specific API may require a custom adapter.
