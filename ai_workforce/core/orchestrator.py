import json
import time
import uuid
import threading
import logging
from typing import Any, Dict, List

from ..db import conn
from . import agent as agent_mod
from . import runtime
from .dag import topo_order, render_ascii

log = logging.getLogger("ai_workforce.orchestrator")
_threads: Dict[str, threading.Thread] = {}


def submit_goal(text: str) -> str:
    gid = f"g-{uuid.uuid4().hex[:8]}"
    conn().execute(
        "INSERT INTO goals (id, text, status, created_at) VALUES (?, ?, 'PLANNING', ?)",
        (gid, text, time.time()),
    )
    plan = agent_mod.decompose_goal(text)
    tasks = plan.get("tasks") or []
    if not tasks:
        tasks = [{"id": "t1", "role": "Manager", "description": text, "deps": []}]
    now = time.time()
    for t in tasks:
        tid = f"{gid}::{t['id']}"
        conn().execute(
            "INSERT INTO tasks (id, goal_id, role, description, deps_json, status, logs, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, 'PENDING', '[]', ?, ?)",
            (tid, gid, t["role"], t["description"], json.dumps(t.get("deps", [])), now, now),
        )
    conn().execute("UPDATE goals SET status = 'RUNNING' WHERE id = ?", (gid,))

    th = threading.Thread(target=_run_goal, args=(gid,), daemon=True)
    _threads[gid] = th
    th.start()
    return gid


def _run_goal(gid: str) -> None:
    try:
        rows = conn().execute(
            "SELECT id, role, description, deps_json FROM tasks WHERE goal_id = ?", (gid,)
        ).fetchall()
        tasks = [
            {"id": r["id"].split("::", 1)[1], "role": r["role"], "description": r["description"], "deps": json.loads(r["deps_json"])}
            for r in rows
        ]
        order = topo_order(tasks)
        for short_id in order:
            full_id = f"{gid}::{short_id}"
            runtime.run_task(gid, full_id)
        final_row = conn().execute(
            "SELECT output FROM tasks WHERE goal_id = ? ORDER BY updated_at DESC LIMIT 1", (gid,)
        ).fetchone()
        conn().execute(
            "UPDATE goals SET status = 'DONE', final_output = ? WHERE id = ?",
            ((final_row["output"] if final_row else "") or "", gid),
        )
    except Exception as e:
        log.exception("goal %s failed: %s", gid, e)
        conn().execute("UPDATE goals SET status = 'FAILED', final_output = ? WHERE id = ?", (str(e), gid))


def get_goal(gid: str) -> Dict[str, Any]:
    g = conn().execute("SELECT * FROM goals WHERE id = ?", (gid,)).fetchone()
    if not g:
        return {}
    rows = conn().execute(
        "SELECT id, role, description, deps_json, status, output FROM tasks WHERE goal_id = ? ORDER BY created_at", (gid,)
    ).fetchall()
    tasks = []
    statuses: Dict[str, str] = {}
    for r in rows:
        short = r["id"].split("::", 1)[1]
        deps = json.loads(r["deps_json"])
        tasks.append({
            "id": short,
            "full_id": r["id"],
            "role": r["role"],
            "description": r["description"],
            "deps": deps,
            "status": r["status"],
            "output": r["output"],
        })
        statuses[short] = r["status"]
    return {
        "id": g["id"],
        "text": g["text"],
        "status": g["status"],
        "final_output": g["final_output"],
        "tasks": tasks,
        "dag_ascii": render_ascii(tasks, statuses),
    }


def list_goals() -> List[Dict[str, Any]]:
    rows = conn().execute("SELECT id, text, status, created_at FROM goals ORDER BY created_at DESC").fetchall()
    return [dict(r) for r in rows]


def wait_done(gid: str, timeout: float = 60.0) -> str:
    deadline = time.time() + timeout
    while time.time() < deadline:
        row = conn().execute("SELECT status FROM goals WHERE id = ?", (gid,)).fetchone()
        if row and row["status"] in ("DONE", "FAILED"):
            return row["status"]
        time.sleep(0.2)
    return "TIMEOUT"


def get_task(full_id: str) -> Dict[str, Any]:
    r = conn().execute("SELECT * FROM tasks WHERE id = ?", (full_id,)).fetchone()
    if not r:
        return {}
    d = dict(r)
    d["deps"] = json.loads(d.pop("deps_json"))
    d["logs"] = json.loads(d["logs"])
    return d
