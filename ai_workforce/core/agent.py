import json
import time
import uuid
import logging
from typing import Any, Dict, List, Optional

from ..config import OPENAI_API_KEY, OPENAI_BASE_URL, MODEL, STUB_LLM
from ..db import conn
from .roles import ROLES

log = logging.getLogger("ai_workforce.agent")

PLAN_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["thought", "action"],
    "properties": {
        "thought": {"type": "string"},
        "action": {
            "type": "object",
            "additionalProperties": False,
            "required": ["kind"],
            "properties": {
                "kind": {"type": "string", "enum": ["tool", "final"]},
                "tool": {"type": ["string", "null"]},
                "args": {"type": ["object", "null"]},
                "final": {"type": ["string", "null"]},
            },
        },
    },
}

DECOMPOSE_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["tasks"],
    "properties": {
        "tasks": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["id", "role", "description", "deps"],
                "properties": {
                    "id": {"type": "string"},
                    "role": {"type": "string"},
                    "description": {"type": "string"},
                    "deps": {"type": "array", "items": {"type": "string"}},
                },
            },
        }
    },
}


_runtime_mode = {"stub": STUB_LLM, "logged": False}


def _client():
    from openai import OpenAI
    return OpenAI(api_key=OPENAI_API_KEY or "sk-stub", base_url=OPENAI_BASE_URL)


def llm_mode() -> str:
    return "stub" if _runtime_mode["stub"] else "live"


def _log_mode_once():
    if not _runtime_mode["logged"]:
        log.info("LLM mode: %s", llm_mode())
        _runtime_mode["logged"] = True


def _stub_decompose(goal: str) -> Dict[str, Any]:
    g = goal.lower()
    if "competitor" in g or "notion" in g or "outreach" in g:
        return {
            "tasks": [
                {"id": "t1", "role": "Researcher", "description": "Identify 5 SaaS competitors to Notion with one-line descriptions.", "deps": []},
                {"id": "t2", "role": "SDR", "description": "Draft a personalized outreach email for each competitor identified in t1.", "deps": ["t1"]},
                {"id": "t3", "role": "Manager", "description": "Compile final deliverable: competitor list + drafted emails into a clean report.", "deps": ["t1", "t2"]},
            ]
        }
    return {
        "tasks": [
            {"id": "t1", "role": "Researcher", "description": f"Research: {goal}", "deps": []},
            {"id": "t2", "role": "Manager", "description": f"Summarize findings for: {goal}", "deps": ["t1"]},
        ]
    }


def _stub_step(role: str, task_desc: str, scratch: List[str], step: int) -> Dict[str, Any]:
    desc_l = task_desc.lower()
    if role == "Researcher" and step == 0:
        return {"thought": "Search web for relevant info.", "action": {"kind": "tool", "tool": "web_search", "args": {"query": task_desc[:80]}, "final": None}}
    if role == "Researcher" and step == 1:
        if "competitor" in desc_l or "notion" in desc_l:
            payload = (
                "Competitors to Notion:\n"
                "1. Coda - all-in-one doc with embedded apps.\n"
                "2. ClickUp - work management with docs and tasks.\n"
                "3. Obsidian - local-first markdown knowledge graph.\n"
                "4. Confluence - Atlassian team wiki for enterprises.\n"
                "5. Roam Research - networked thought outliner."
            )
        else:
            payload = f"Findings for: {task_desc}"
        return {"thought": "Synthesize findings.", "action": {"kind": "final", "tool": None, "args": None, "final": payload}}
    if role == "Developer" and step == 0:
        return {"thought": "Write a small script.", "action": {"kind": "tool", "tool": "python_exec", "args": {"code": "print('developer ran')"}, "final": None}}
    if role == "Developer":
        return {"thought": "Done.", "action": {"kind": "final", "tool": None, "args": None, "final": "Developer completed task."}}
    if role == "SDR":
        if "competitor" in desc_l or "outreach" in desc_l or "notion" in desc_l:
            emails = []
            targets = [
                ("Coda", "all-in-one docs"),
                ("ClickUp", "work management"),
                ("Obsidian", "local-first knowledge"),
                ("Confluence", "enterprise wiki"),
                ("Roam Research", "networked notes"),
            ]
            for name, niche in targets:
                emails.append(
                    f"To: partnerships@{name.lower().replace(' ', '')}.com\n"
                    f"Subject: Collaboration idea for {name}\n\n"
                    f"Hi {name} team,\n\nI admire how you've built around {niche}. "
                    f"We're working on tooling that complements your stack and would love to compare notes. "
                    f"Open to a 15-min call next week?\n\nBest,\nThe SDR"
                )
            return {"thought": "Draft outreach emails.", "action": {"kind": "final", "tool": None, "args": None, "final": "\n\n---\n\n".join(emails)}}
        return {"thought": "Draft outreach.", "action": {"kind": "final", "tool": None, "args": None, "final": "Outreach draft ready."}}
    if role == "Manager":
        compiled = "FINAL REPORT\n" + "\n\n".join(scratch[-4:]) if scratch else "FINAL REPORT\n(no prior context)"
        return {"thought": "Compile final report.", "action": {"kind": "final", "tool": None, "args": None, "final": compiled}}
    if role == "Analyst":
        return {"thought": "Analyze.", "action": {"kind": "final", "tool": None, "args": None, "final": f"Analysis: {task_desc}"}}
    return {"thought": "Done.", "action": {"kind": "final", "tool": None, "args": None, "final": "Task complete."}}


def _structured_call(messages: List[Dict[str, str]], schema: Dict[str, Any], name: str) -> Dict[str, Any]:
    client = _client()
    last_err: Optional[Exception] = None
    for attempt in range(3):
        try:
            resp = client.chat.completions.create(
                model=MODEL,
                messages=messages,
                response_format={
                    "type": "json_schema",
                    "json_schema": {"name": name, "schema": schema, "strict": True},
                },
                timeout=30,
            )
            txt = resp.choices[0].message.content or "{}"
            return json.loads(txt)
        except Exception as e:
            last_err = e
            log.warning("LLM call failed (attempt %d): %s", attempt + 1, e)
            time.sleep(0.5 * (attempt + 1))
    raise RuntimeError(f"LLM failed after retries: {last_err}")


def decompose_goal(goal_text: str) -> Dict[str, Any]:
    _log_mode_once()
    if _runtime_mode["stub"]:
        return _stub_decompose(goal_text)
    try:
        return _structured_call(
            messages=[
                {"role": "system", "content": (
                    "You are an orchestration Manager. Decompose the user's goal into a DAG of subtasks. "
                    "Roles allowed: Researcher, Developer, SDR, Analyst, Manager. "
                    "Each task has an id (t1, t2, ...), role, description, and deps (list of task ids it depends on). "
                    "Final task should typically be a Manager synthesis task."
                )},
                {"role": "user", "content": f"Goal: {goal_text}"},
            ],
            schema=DECOMPOSE_SCHEMA,
            name="dag_plan",
        )
    except Exception as e:
        log.warning("decompose_goal falling back to stub: %s", e)
        _runtime_mode["stub"] = True
        return _stub_decompose(goal_text)


def agent_step(role: str, task_desc: str, tools_desc: str, scratch: List[str], step: int) -> Dict[str, Any]:
    _log_mode_once()
    if _runtime_mode["stub"]:
        return _stub_step(role, task_desc, scratch, step)
    sys = ROLES.get(role, {}).get("system_prompt", "You are an autonomous agent.")
    history = "\n".join(scratch[-12:]) if scratch else "(none)"
    user = (
        f"Task: {task_desc}\n\n"
        f"Available tools:\n{tools_desc}\n\n"
        f"Scratchpad so far:\n{history}\n\n"
        "Decide your next action. Return JSON. If you can answer now, use kind='final' with 'final' set. "
        "Otherwise use kind='tool' with 'tool' and 'args'."
    )
    try:
        return _structured_call(
            messages=[
                {"role": "system", "content": sys},
                {"role": "user", "content": user},
            ],
            schema=PLAN_SCHEMA,
            name="agent_step",
        )
    except Exception as e:
        log.warning("agent_step falling back to stub: %s", e)
        _runtime_mode["stub"] = True
        return _stub_step(role, task_desc, scratch, step)


def create_agent(role: str, name: str) -> Dict[str, Any]:
    aid = f"a-{uuid.uuid4().hex[:8]}"
    sp = ROLES.get(role, {}).get("system_prompt", f"You are a {role}.")
    conn().execute(
        "INSERT INTO agents (id, role, name, system_prompt, model, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (aid, role, name, sp, MODEL, time.time()),
    )
    return {"id": aid, "role": role, "name": name, "model": MODEL}


def list_agents() -> List[Dict[str, Any]]:
    rows = conn().execute("SELECT id, role, name, model, created_at FROM agents ORDER BY created_at").fetchall()
    return [dict(r) for r in rows]


def get_or_create_agent_for_role(role: str) -> Dict[str, Any]:
    row = conn().execute("SELECT id, role, name, model FROM agents WHERE role = ? ORDER BY created_at LIMIT 1", (role,)).fetchone()
    if row:
        return dict(row)
    return create_agent(role, f"Auto-{role}")
