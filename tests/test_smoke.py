import os
os.environ["STUB_LLM"] = "1"

from ai_workforce.db import init
init()
import ai_workforce.tools  # noqa
from ai_workforce.core import agent, orchestrator, approvals
from ai_workforce.tools import registry as toolreg


def test_tools_registered():
    names = {t.name for t in toolreg.all_tools()}
    assert {"web_search", "file_read", "file_write", "http_request", "python_exec", "delegate"} <= names


def test_create_agent():
    a = agent.create_agent("Researcher", "Test")
    assert a["id"].startswith("a-")


def test_goal_runs():
    approvals.set_auto_approve(True)
    gid = orchestrator.submit_goal("Find 5 SaaS competitors to Notion and draft outreach emails")
    status = orchestrator.wait_done(gid, timeout=30)
    assert status == "DONE"
    g = orchestrator.get_goal(gid)
    assert g["status"] == "DONE"
    assert any(t["status"] == "DONE" for t in g["tasks"])
