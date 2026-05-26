# AI Workforce OS

A production-grade multi-agent execution platform — not a chatbot. Agents have
roles, take high-level goals, plan, delegate, execute via tools, persist memory,
and run on a task DAG with human approval checkpoints.

## Architecture

```
                    +------------------------+
   user goal -----> |     Orchestrator       |---+
                    |  (DAG planner, manager) |   |
                    +-----------+------------+   |
                                |                |
              decompose_goal()  v                v
                       +-----------+    +---------------+
                       |   Agent   |<-->|   Tools       |
                       |  (LLM)    |    | web_search,   |
                       +-----------+    | file_io,      |
                            ^           | http_request, |
                            |           | python_exec,  |
                            v           | delegate      |
                       +-----------+    +---------------+
                       |  Memory   |             ^
                       | (SQLite + |             |
                       |  scratch) |   +---------+--------+
                       +-----------+   |   Approvals      |
                                       | (HITL gating)    |
                                       +------------------+
                              |
                              v
                       +-----------+
                       |   API     | <-- FastAPI HTML + JSON
                       +-----------+
```

States: `IDLE / RUNNING / WAITING_APPROVAL / DONE / FAILED`.

## Run it

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# end-to-end demo (no network required)
STUB_LLM=1 python demo.py

# web console
./run.sh
# open http://localhost:8000/
```

Env vars: `OPENAI_API_KEY`, `SERPAPI_API_KEY`, `STUB_LLM=1` to force stub mode.
LLM goes through `https://api.openai.com.proxy.chorus.com/v1` using model
`gpt-5.2-codex`. SerpApi via `https://serpapi.com.proxy.chorus.com/search`.
Both fall back to canned stubs if the network or keys are missing.

## Example walkthrough

1. POST `/goals` with `"Find 5 SaaS competitors to Notion and draft outreach emails"`.
2. Manager decomposes into a DAG: t1 Researcher → t2 SDR → t3 Manager.
3. Each task is dispatched to an agent of its role. The agent loops:
   `perceive → decide (structured JSON) → execute tool → observe → repeat`.
4. Tools requiring human review (python_exec, non-GET HTTP, sending output)
   pause as `WAITING_APPROVAL` until approved via `/approvals/{id}`.
5. Final synthesis is exposed at `/goals/{id}` and the dashboard `/`.

## API

| Method | Path | Description |
| ------ | ---- | ----------- |
| POST | `/agents` | `{role, name}` → create an agent |
| GET | `/agents` | list agents |
| POST | `/goals` | `{text}` → submit a goal; returns `{goal_id}` |
| GET | `/goals` | list goals |
| GET | `/goals/{id}` | goal status + DAG + tasks + outputs |
| GET | `/tasks/{full_id}` | task detail with step logs |
| GET | `/approvals` | pending and recent approvals |
| POST | `/approvals/{id}` | `{decision: "approve"\|"reject"}` |
| GET | `/` | HTML ops console (auto-refresh) |

## Extending

Drop a new module in `ai_workforce/tools/` that calls
`registry.register(Tool(...))`. Import it from `ai_workforce/tools/__init__.py`.
Reference it in `ai_workforce/core/roles.py` to make it available to specific
roles. Approval gating is configured in `core/approvals.py`.

## Limitations

- Single-process; in-memory scratchpad won't survive restart (long-term memory
  in SQLite does).
- "Embeddings" are hash-bucket fakes; recall is keyword + recency.
- Stub LLM is good enough for the canned competitor/outreach demo only.
- Approval timeout is 120s; tasks fail open (skip) on rejection.
