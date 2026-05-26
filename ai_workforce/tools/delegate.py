from typing import Any, Dict
from .registry import Tool, register


def _run(args: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "delegated": True,
        "role": args.get("role"),
        "subtask": args.get("subtask"),
        "note": "Delegation registered; orchestrator will schedule a subtask.",
    }


register(Tool(
    name="delegate",
    description="Delegate a subtask to another role (Researcher, Developer, SDR, Analyst).",
    schema={
        "type": "object",
        "required": ["role", "subtask"],
        "properties": {"role": {"type": "string"}, "subtask": {"type": "string"}},
    },
    run=_run,
))
