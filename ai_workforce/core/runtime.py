import json
import time
import logging
from typing import Any, Dict, List

from ..db import conn
from ..config import MAX_STEPS
from ..tools import registry as toolreg
from .roles import ROLES
from .memory import scratchpad, remember
from . import agent as agent_mod
from . import approvals

log = logging.getLogger("ai_workforce.runtime")


def _log(goal_id: str, task_id: str, level: str, msg: str) -> None:
    conn().execute(
        "INSERT INTO logs (goal_id, task_id, level, msg, created_at) VALUES (?, ?, ?, ?, ?)",
        (goal_id, task_id, level, msg, time.time()),
    )
    log.info("[%s/%s] %s: %s", goal_id, task_id, level, msg)


def _set_task(task_id: str, **fields) -> None:
    fields["updated_at"] = time.time()
    cols = ", ".join(f"{k} = ?" for k in fields)
    vals = list(fields.values()) + [task_id]
    conn().execute(f"UPDATE tasks SET {cols} WHERE id = ?", vals)


def _append_log(task_id: str, line: str) -> None:
    row = conn().execute("SELECT logs FROM tasks WHERE id = ?", (task_id,)).fetchone()
    if not row:
        return
    arr = json.loads(row["logs"])
    arr.append({"t": time.time(), "line": line})
    conn().execute("UPDATE tasks SET logs = ?, updated_at = ? WHERE id = ?", (json.dumps(arr), time.time(), task_id))


def _dep_outputs(goal_id: str, deps: List[str]) -> str:
    if not deps:
        return ""
    full_ids = [f"{goal_id}::{d}" for d in deps]
    rows = conn().execute(
        f"SELECT id, output FROM tasks WHERE goal_id = ? AND id IN ({','.join('?' * len(full_ids))})",
        (goal_id, *full_ids),
    ).fetchall()
    parts = []
    for r in rows:
        if r["output"]:
            parts.append(f"[{r['id']} output]\n{r['output']}")
    return "\n\n".join(parts)


def run_task(goal_id: str, task_id: str) -> str:
    row = conn().execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    if not row:
        raise RuntimeError(f"task {task_id} missing")
    task = dict(row)
    role = task["role"]
    deps = json.loads(task["deps_json"])
    dep_ctx = _dep_outputs(goal_id, deps)

    agent = agent_mod.get_or_create_agent_for_role(role)
    agent_id = agent["id"]
    _set_task(task_id, status="RUNNING", agent_id=agent_id)
    _log(goal_id, task_id, "INFO", f"Task RUNNING role={role} agent={agent_id}")

    if dep_ctx:
        scratchpad.append(agent_id, f"Context from dependencies:\n{dep_ctx}")

    tools_for_role = ROLES.get(role, {}).get("tools", [])
    tools_desc = toolreg.describe_for_role(tools_for_role)

    final_output = ""
    for step in range(MAX_STEPS):
        scratch = scratchpad.get(agent_id)
        try:
            decision = agent_mod.agent_step(role, task["description"], tools_desc, scratch, step)
        except Exception as e:
            _log(goal_id, task_id, "ERROR", f"step {step} agent failed: {e}")
            _append_log(task_id, f"agent_step error: {e}")
            _set_task(task_id, status="FAILED", output=str(e))
            return ""
        thought = decision.get("thought", "")
        action = decision.get("action", {})
        kind = action.get("kind")
        _append_log(task_id, f"step {step} thought: {thought}")
        _log(goal_id, task_id, "INFO", f"step {step} kind={kind} thought={thought[:80]}")
        scratchpad.append(agent_id, f"step {step} thought: {thought}")

        if kind == "final":
            final_output = action.get("final") or ""
            _append_log(task_id, f"FINAL: {final_output[:200]}")
            remember(agent_id, "final", f"Task {task_id}: {final_output[:500]}")
            break

        if kind == "tool":
            tool_name = action.get("tool")
            args = action.get("args") or {}
            if not tool_name or tool_name not in [t.name for t in toolreg.all_tools()]:
                _append_log(task_id, f"unknown tool: {tool_name}")
                scratchpad.append(agent_id, f"step {step} error: unknown tool {tool_name}")
                continue
            if approvals.needs_approval(tool_name, args):
                aid = approvals.request_approval(task_id, tool_name, args)
                _set_task(task_id, status="WAITING_APPROVAL")
                _log(goal_id, task_id, "INFO", f"awaiting approval {aid} for {tool_name}")
                _append_log(task_id, f"awaiting approval {aid} for {tool_name}")
                decision_status = approvals.wait_for(aid, timeout=120)
                _set_task(task_id, status="RUNNING")
                if decision_status != "APPROVED":
                    _append_log(task_id, f"approval {aid} {decision_status}; skipping")
                    scratchpad.append(agent_id, f"step {step} tool {tool_name} not approved")
                    continue
            try:
                tool = toolreg.get(tool_name)
                result = tool.run(args)
            except Exception as e:
                result = {"error": str(e)}
            scratchpad.append(agent_id, f"step {step} tool {tool_name} -> {json.dumps(result)[:500]}")
            _append_log(task_id, f"tool {tool_name} result: {json.dumps(result)[:500]}")
            remember(agent_id, "tool_use", f"{tool_name}({json.dumps(args)[:200]}) -> {json.dumps(result)[:300]}")
            continue

        scratchpad.append(agent_id, f"step {step} unknown kind {kind}")
        _append_log(task_id, f"unknown kind {kind}")
    else:
        final_output = final_output or "(max steps reached)"

    _set_task(task_id, status="DONE", output=final_output)
    _log(goal_id, task_id, "INFO", "task DONE")
    return final_output
