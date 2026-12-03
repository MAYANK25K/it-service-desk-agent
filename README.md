# IT Service Desk Agent

[![CI](https://github.com/MAYANK25K/it-service-desk-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/MAYANK25K/it-service-desk-agent/actions/workflows/ci.yml)

A local, stateful, multi-agent IT Service Desk assistant. It answers questions from internal runbooks using retrieval-augmented generation (RAG) with citations, and it performs operational actions (open a ticket, restart a server, escalate an incident) only after a human approves them.

Everything runs on your own machine: the language model and embeddings come from [Ollama](https://ollama.com), the vector store is ChromaDB, and conversations and tickets live in local SQLite files.

**Stack:** Python, LangChain, LangGraph, Ollama (`llama3.1:8b`, `nomic-embed-text`), ChromaDB, FastAPI, React (Vite).

## What it does

- **Answers from the knowledge base.** Six IT documents (incident runbook, SLA policy, escalation matrix, VPN guide, server restart SOP, access management policy) are indexed. Answers cite their source in the form `[Source: sla_policy.md, Section 3]`, and the web UI shows them as citation pills next to the answer.
- **Says so when it does not know.** If the retrieved passages do not contain the answer, it replies that it could not find it instead of guessing.
- **Acts, but only with approval.** Requests to open a ticket, restart a server or escalate an incident are turned into a structured proposal with a risk level and an impact summary. The graph pauses before the tool runs. You can approve, edit or reject.
- **Remembers.** Conversations are checkpointed to SQLite, so they survive a restart, including one that is waiting for approval.
- **Two interfaces.** A streaming terminal chat (`app.py`) and a React web UI backed by a FastAPI server.

## Demo

**Web UI**

| New chat | A cited answer |
|---|---|
| ![New chat screen](docs/screenshots/01-welcome.png) | ![A cited answer with its agent steps](docs/screenshots/02-cited-answer.png) |

| Approval card | History |
|---|---|
| ![Approval card for a proposed action](docs/screenshots/03-approval-card.png) | ![Conversations grouped by day](docs/screenshots/04-history.png) |

| Confirming the delete | |
|---|---|
![Confirming the deletion of a conversation](docs/screenshots/05-delete-confirm.png)

**Terminal**, a cited answer and a question the documents do not cover:

```text
You: What is the P1 response time?

  [supervisor] intent = rag (10.6s)

Agent: * The P1 response time is within 15 minutes [Source: sla_policy.md, Section 3].
  [rag_agent] retrieved 4 chunks and answered (15.8s)

You: What is the policy for using personal USB drives?

  [supervisor] intent = rag (5.0s)
  [rag_agent] retrieved 0 chunks and answered (20.1s)

Agent: I couldn't find an answer to that in the IT knowledge base. Try rephrasing your question, or contact the Service Desk directly.
```

More sessions, including editing and approving a ticket and rejecting a high-risk production restart, are in [docs/transcripts.md](docs/transcripts.md).

## Architecture

```mermaid
graph TD;
    start([Start]) --> supervisor
    supervisor -->|general| direct_responder
    supervisor -->|rag| rag_agent
    supervisor -->|action| action_planner
    direct_responder --> stop([End])
    rag_agent --> stop
    action_planner -->|no action, asks a question| stop
    action_planner -->|action prepared - waits for approval| tool_executor
    tool_executor --> stop
```

The graph is built in `agents/graph.py` and compiled with a SQLite checkpointer and `interrupt_before=["tool_executor"]`. That pause is where the human decision happens.

| Node | What it does |
|---|---|
| `supervisor` | Classifies the latest message as `general`, `rag` or `action`, using the last few messages for context. If the router fails, it defaults to a knowledge-base lookup. |
| `direct_responder` | Handles small talk and questions about the conversation itself. |
| `rag_agent` | Corrective RAG: retrieve, grade the passages for relevance, rewrite the query and retry once if they are not relevant, then answer with citations or return the not-found message. |
| `action_planner` | Asks the model for a structured plan, then checks it in code (see below). Asks the user a question when a required detail is missing. |
| `tool_executor` | Runs after the human decision. Rejecting cancels the request and changes nothing. |

### Where the code, not the model, decides

The 8B model is not trusted with anything safety-relevant. `action_planner` enforces these in code:

- A ticket ID or server name is accepted only if it appears in the conversation text.
- For restarts, the environment (`production` or `non-production`) is detected from the text, not taken from the model. If the latest message mentions both kinds (for example "production" and "test"), the planner asks instead of choosing.
- Arguments are validated with Pydantic (ticket IDs look like `INC-0001`, priorities are P1 to P4, escalation levels are L2 to L4), and a referenced ticket must exist.
- The risk level and impact summary come from `assess_impact` in `agents/tools.py`, not from the model.

### Hybrid retrieval

`retrieve()` in `agents/retriever.py` runs two searches over the same ChromaDB chunks and merges them:

1. **Dense:** embedding search with `nomic-embed-text`.
2. **Keyword:** BM25, written in plain Python (`agents/bm25.py`, no extra dependency) and built from the live collection, so re-running `ingest.py` never leaves it stale.

The two rankings are merged with reciprocal rank fusion (`agents/fusion.py`). Filters apply to both searches. Set `RETRIEVAL_MODE=dense` to switch back to embeddings only.

## Setup

Developed and tested on Windows with Python 3.13 and Node 25. The commands below use PowerShell.

**1. Install Ollama** and pull the two models:

```powershell
ollama pull llama3.1:8b
ollama pull nomic-embed-text
```

**2. Create the Python environment and install the dependencies:**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

**3. Index the knowledge base** (needs Ollama running):

```powershell
python ingest.py
```

Re-run it after editing anything in `data/`. It adds new chunks and removes stale ones. `python ingest.py --rebuild` clears the collection and re-embeds everything.

**4a. Terminal chat:**

```powershell
python app.py
```

Other options: `python app.py --list-threads` lists saved conversations, and `python app.py --thread-id <id>` resumes one, including one that is waiting for approval.

**4b. Web UI.** Start the API in one terminal:

```powershell
python -m uvicorn api.main:app --port 8000
```

and the frontend in another:

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The API's interactive documentation is at http://localhost:8000/docs.

### Configuration

All settings are environment variables, read from `.env` (see `.env.example`):

| Variable | Default | Meaning |
|---|---|---|
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Where Ollama is running |
| `CHAT_MODEL` | `llama3.1:8b` | Chat model |
| `EMBED_MODEL` | `nomic-embed-text` | Embedding model |
| `COLLECTION_NAME` | `it_service_desk` | ChromaDB collection |
| `RETRIEVAL_TOP_K` | `4` | Passages given to the answer step |
| `RETRIEVAL_POOL` | `20` | Candidates each search contributes before fusion |
| `RETRIEVAL_MODE` | `hybrid` | `hybrid` or `dense` |
| `OLLAMA_TIMEOUT` | `300` | Seconds to wait for a model response before giving up |

Runtime data is written to `storage/` (git-ignored): the vector store, the conversation checkpoints (`checkpoints.sqlite`) and the demo operations database (`ops.db`, holding tickets, restarts and escalations).

## The actions

| Action | Fields | Risk |
|---|---|---|
| `create_ticket` | title, description, priority (P1 to P4) | low |
| `restart_server` | server name, environment, reason, optional ticket ID | medium for non-production, high for production |
| `escalate_incident` | ticket ID, level (L2, L3, L4), reason | medium for L2, high for L3 and L4 |

For a production restart, the approval card states the maintenance window defined in the server restart SOP (SOP-SRV-007). The text is written into `assess_impact`, not read from the document at run time. The window is shown to the human, but the code does not enforce it. The human decision is the control.

These actions write to a local SQLite file. They demonstrate the approval flow and are not connected to a real ticketing system.

## API

Base path `/api`. The server allows requests from `http://localhost:5173` and `http://127.0.0.1:5173` only, and has no authentication.

| Method and path | Purpose |
|---|---|
| `GET /health` | Status and model name |
| `GET /threads` | The 20 most recent saved conversations, newest first |
| `POST /threads` | New conversation ID |
| `GET /threads/{id}/messages` | History, plus the pending action if one is waiting |
| `POST /threads/{id}/chat` | Send a message; the reply streams as server-sent events. `409` if the conversation is waiting for a decision or is already answering a message |
| `POST /threads/{id}/decision` | Body `{"decision": "approve" \| "reject" \| "edit", "args": {...}}`. `409` if nothing is waiting, `422` for an invalid edit |
| `DELETE /threads/{id}` | Delete a conversation. `204` on success, `404` if unknown, `409` if it is mid-reply. Tickets it created are kept |

The chat stream sends these events:

| Event | Data |
|---|---|
| `step` | `{node, summary, seconds}` for each node that ran |
| `token` | `{text}` for each streamed piece of the answer |
| `message` | `{text}` when a reply was not streamed token by token |
| `sources` | `{sources: [{source, doc_id, section_ref, section, cited}]}` |
| `interrupt` | `{action}` with `{tool_name, args, risk, impact_summary}` when approval is needed |
| `error` | `{message}` |
| `done` | `{}` |

## Evaluation

`python -m evals.eval_harness` runs 10 prompts through the real graph, with a temporary ticket database so real tickets are never touched, and scores four things:

| Score | Meaning | Result |
|---|---|---|
| Routing accuracy | The recorded intent matches the expected one (10 prompts) | 10/10 |
| Citation faithfulness | Every citation points to a passage that was actually retrieved, and the expected document is cited (5 questions) | 5/5 |
| Out-of-scope refusal | Questions the documents do not cover get the not-found reply (2 questions) | 2/2 |
| HITL state recovery | A waiting approval survives a restart, and rejecting it afterwards runs nothing | 1/1 |

Measured with `llama3.1:8b` and hybrid retrieval; the full run is saved in `evals/last_eval_report.json`. This is one run of 10 prompts on a small local model, so read it as a snapshot, not a benchmark. Faithfulness here means the citations are grounded in retrieved passages. It does not verify that every stated fact is correct.

On retrieval alone, `python -m evals.retrieval_check` compares dense and hybrid on 18 queries (the 10 natural questions plus 8 exact-term queries such as `error 691` and `POL-SLA-001 reporting`). Both modes pass 18/18 with no regressions, and hybrid improves one rank. With only 49 chunks, dense search already finds everything, so hybrid is neutral to slightly better here.

### Running the checks

These use scripted nodes and temporary databases:

```powershell
python -m evals.hybrid_check
python -m evals.scoring_check
python -m evals.delete_check
python -m evals.decision_check
python -m evals.sse_check
python -m evals.api_check
python -m evals.persistence_check
python -m evals.events_check
python -m evals.streaming_check
python -m evals.hitl_check
python -m evals.planner_check
python -m evals.placeholder_check
python -m evals.chat_guard_check
python -m evals.robustness_check
```

Or run all fourteen offline suites at once with `pip install pytest` then `pytest -q`. CI runs this, plus the frontend checks and build, on every pull request.

These call Ollama and the real index:

```powershell
python -m evals.retrieval_check
python -m evals.routing_check
python -m evals.action_check
python -m evals.eval_harness
```

The frontend's helper checks:

```powershell
cd frontend
npm run check
npm run build
```

## Project layout

```
app.py                 terminal chat
ingest.py              index data/ into ChromaDB
data/                  the six knowledge-base documents
agents/                graph, nodes, tools, retrieval, persistence
api/                   FastAPI app, routes, server-sent events
evals/                 checks and the evaluation harness
docs/                  screenshots and sample terminal sessions
frontend/              React (Vite) web UI
```

## Known limitations

- **Windows Application Control.** Smart App Control can block unsigned native packages. This project hit it three ways: `ormsgpack` is pinned to 1.12.2, Vite uses the WebAssembly build of rollup, and the `grpc` module that ChromaDB imports was blocked intermittently, twice during development (the same file loaded normally on the retry each time). If you see `DLL load failed ... An Application Control policy has blocked this file`, run the command again.
- **Planner trust.** The planner reads server names and ticket IDs from the conversation text. A request such as "restart the server" can resolve to a server named earlier in the same conversation.
- **Retrieval uses the latest message only.** A follow-up question without its own keywords may not find the right passage.
- **Slow first call.** The first router or answer call after startup is slow while the model loads.
- **Old conversations.** Agent steps and source chips are not stored with a conversation. Citations still render as pills from the saved text.
- **Deleting while another client is replying.** The API refuses to delete a conversation that one of its own streams is answering. It cannot see a turn running in the terminal chat, which shares the same database.
- **No authentication, one user.** The API is meant for localhost.
- **Keyword search is rebuilt on every query.** The BM25 index is built from every chunk each time a question is asked. That is instant for 49 chunks and would need a stored index for a large collection.
- **Small knowledge base.** Six documents (49 chunks), so retrieval results say little about larger collections.