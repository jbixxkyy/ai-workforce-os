import json
import time
import uuid
import threading
from typing import Dict, Any, List, Optional
from ..db import conn

APPROVAL_REQUIRED_TOOLS = {"python_exec"}
APPROVAL_REQUIRED_HTTP_METHODS = {"POST", "PUT", "DELETE", "PATCH"}

_events: Dict[str, threading.Event] = {}
_decisions: Dict[str, str] = {}
_auto_approve = {"on": False}


def set_auto_approve(on: bool) -> None:
    _auto_approve["on"] = on


def needs_approval(tool: str, args: Dict[str, Any]) -> bool:
    if tool in APPROVAL_REQUIRED_TOOLS:
        return True
    if tool == "http_request":
        method = (args.get("method") or "GET").upper()
        if method in APPROVAL_REQUIRED_HTTP_METHODS:
            return True
    if tool == "send_output":
        return True
    return False


def request_approval(task_id: str, tool: str, args: Dict[str, Any]) -> str:
    aid = f"ap-{uuid.uuid4().hex[:8]}"
    conn().execute(
        "INSERT INTO approvals (id, task_id, tool, args_json, status, created_at) VALUES (?, ?, ?, ?, 'PENDING', ?)",
        (aid, task_id, tool, json.dumps(args), time.time()),
    )
    _events[aid] = threading.Event()
    if _auto_approve["on"]:
        decide(aid, "approve")
    return aid


def wait_for(aid: str, timeout: float = 120.0) -> str:
    ev = _events.get(aid)
    if ev is None:
        row = conn().execute("SELECT status FROM approvals WHERE id = ?", (aid,)).fetchone()
        return row["status"] if row else "REJECTED"
    ev.wait(timeout=timeout)
    return _decisions.get(aid, "REJECTED")


def decide(aid: str, decision: str) -> bool:
    status = "APPROVED" if decision == "approve" else "REJECTED"
    row = conn().execute("SELECT status FROM approvals WHERE id = ?", (aid,)).fetchone()
    if not row:
        return False
    conn().execute(
        "UPDATE approvals SET status = ?, decided_at = ? WHERE id = ?",
        (status, time.time(), aid),
    )
    _decisions[aid] = status
    ev = _events.get(aid)
    if ev:
        ev.set()
    return True


def list_pending() -> List[Dict[str, Any]]:
    rows = conn().execute(
        "SELECT id, task_id, tool, args_json, status, created_at FROM approvals WHERE status = 'PENDING' ORDER BY created_at"
    ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["args"] = json.loads(d.pop("args_json"))
        out.append(d)
    return out


def list_all() -> List[Dict[str, Any]]:
    rows = conn().execute(
        "SELECT id, task_id, tool, args_json, status, created_at, decided_at FROM approvals ORDER BY created_at DESC LIMIT 50"
    ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["args"] = json.loads(d.pop("args_json"))
        out.append(d)
    return out
