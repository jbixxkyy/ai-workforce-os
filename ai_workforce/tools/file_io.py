from pathlib import Path
from typing import Any, Dict
from .registry import Tool, register
from ..config import WORKSPACE_DIR


def _safe(path: str) -> Path:
    p = (WORKSPACE_DIR / path).resolve()
    if not str(p).startswith(str(WORKSPACE_DIR.resolve())):
        raise ValueError("path escapes workspace")
    return p


def _read(args: Dict[str, Any]) -> Dict[str, Any]:
    p = _safe(args["path"])
    if not p.exists():
        return {"error": "not found", "path": str(p)}
    return {"path": str(p), "content": p.read_text(encoding="utf-8", errors="replace")}


def _write(args: Dict[str, Any]) -> Dict[str, Any]:
    p = _safe(args["path"])
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(args["content"], encoding="utf-8")
    return {"path": str(p), "bytes": len(args["content"])}


register(Tool(
    name="file_read",
    description="Read a UTF-8 text file from agent workspace.",
    schema={"type": "object", "required": ["path"], "properties": {"path": {"type": "string"}}},
    run=_read,
))

register(Tool(
    name="file_write",
    description="Write a UTF-8 text file into agent workspace.",
    schema={
        "type": "object",
        "required": ["path", "content"],
        "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
    },
    run=_write,
))
