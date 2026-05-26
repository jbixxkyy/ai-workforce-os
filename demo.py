import os
import sys
import time
import json
import logging
import threading

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

from ai_workforce.db import init as db_init
db_init()
import ai_workforce.tools  # noqa: F401
from ai_workforce.core import agent as agent_mod
from ai_workforce.core import orchestrator
from ai_workforce.core import approvals


def _auto_approver_loop(stop_event: threading.Event):
    while not stop_event.is_set():
        for a in approvals.list_pending():
            print(f"[auto-approve] approving {a['id']} {a['tool']}")
            approvals.decide(a["id"], "approve")
        stop_event.wait(0.3)


def main() -> int:
    print("=" * 70)
    print("AI WORKFORCE OS — DEMO")
    print("=" * 70)
    print(f"LLM mode: {agent_mod.llm_mode()}")

    approvals.set_auto_approve(True)
    stop = threading.Event()
    t = threading.Thread(target=_auto_approver_loop, args=(stop,), daemon=True)
    t.start()

    for role, name in [("Manager", "Mira"), ("Researcher", "Riley"), ("Developer", "Devin"), ("SDR", "Sam")]:
        a = agent_mod.create_agent(role, name)
        print(f"hired: {a['name']} ({a['role']}) -> {a['id']}")

    goal_text = "Find 5 SaaS competitors to Notion and draft outreach emails for each."
    print(f"\nGoal: {goal_text}\n")
    gid = orchestrator.submit_goal(goal_text)
    print(f"goal_id: {gid}")

    status = orchestrator.wait_done(gid, timeout=90)
    print(f"goal final status: {status}")

    g = orchestrator.get_goal(gid)
    print("\n" + g.get("dag_ascii", ""))
    print("\n--- TASK OUTPUTS ---")
    for tk in g.get("tasks", []):
        print(f"\n[{tk['id']}] role={tk['role']} status={tk['status']}")
        print(f"  desc: {tk['description']}")
        out = (tk.get("output") or "").strip()
        if out:
            for line in out.splitlines()[:20]:
                print(f"    {line}")

    print("\n--- FINAL OUTPUT ---")
    print((g.get("final_output") or "(none)")[:2000])

    stop.set()
    ok = status == "DONE"
    print("\nDEMO " + ("OK" if ok else "FAILED"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
