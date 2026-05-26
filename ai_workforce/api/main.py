import logging
from fastapi import FastAPI, HTTPException, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel
from typing import Optional

from ..db import init as db_init, conn
from ..core import agent as agent_mod
from ..core import orchestrator
from ..core import approvals
from .templates import render_dashboard

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

app = FastAPI(title="AI Workforce OS")
db_init()
import ai_workforce.tools  # noqa: F401  ensure tool registration


class CreateAgentReq(BaseModel):
    role: str
    name: str


class CreateGoalReq(BaseModel):
    text: str


class DecideReq(BaseModel):
    decision: str


@app.post("/agents")
def create_agent(req: CreateAgentReq):
    return agent_mod.create_agent(req.role, req.name)


@app.get("/agents")
def list_agents():
    return agent_mod.list_agents()


@app.post("/goals")
def create_goal(req: CreateGoalReq):
    gid = orchestrator.submit_goal(req.text)
    return {"goal_id": gid}


@app.get("/goals")
def list_goals():
    return orchestrator.list_goals()


@app.get("/goals/{gid}")
def get_goal(gid: str):
    g = orchestrator.get_goal(gid)
    if not g:
        raise HTTPException(404, "not found")
    return g


@app.get("/tasks/{tid:path}")
def get_task(tid: str):
    t = orchestrator.get_task(tid)
    if not t:
        raise HTTPException(404, "not found")
    return t


@app.get("/approvals")
def get_approvals():
    return {"pending": approvals.list_pending(), "all": approvals.list_all()}


@app.post("/approvals/{aid}")
def decide_approval(aid: str, req: DecideReq):
    ok = approvals.decide(aid, req.decision)
    if not ok:
        raise HTTPException(404, "not found")
    return {"ok": True, "decision": req.decision}


def _collect_logs(limit: int = 30):
    rows = conn().execute(
        "SELECT goal_id, task_id, level, msg, created_at FROM logs ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    return [f"{r['level']} [{r['goal_id'] or '-'}/{r['task_id'] or '-'}] {r['msg']}" for r in reversed(rows)]


@app.get("/", response_class=HTMLResponse)
def dashboard():
    goals = orchestrator.list_goals()
    enriched = []
    for g in goals[:5]:
        enriched.append(orchestrator.get_goal(g["id"]) or g)
    state = {
        "mode": agent_mod.llm_mode(),
        "agents": agent_mod.list_agents(),
        "goals": enriched,
        "approvals": approvals.list_all(),
        "logs": _collect_logs(30),
    }
    return HTMLResponse(render_dashboard(state))


@app.post("/ui/goal")
def ui_goal(text: str = Form(...)):
    orchestrator.submit_goal(text)
    return RedirectResponse("/", status_code=303)


@app.post("/ui/agent")
def ui_agent(name: str = Form(...), role: str = Form(...)):
    agent_mod.create_agent(role, name or f"Auto-{role}")
    return RedirectResponse("/", status_code=303)


@app.post("/debug/seed-approval")
def debug_seed_approval():
    """Test helper: inserts a pending approval to demonstrate the HITL flow."""
    aid = approvals.request_approval("demo-task", "python_exec", {"code": "print('hello world from sandboxed exec')", "timeout": 10})
    return {"approval_id": aid}
