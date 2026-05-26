from typing import Callable, Dict, Any, List
from dataclasses import dataclass


@dataclass
class Tool:
    name: str
    description: str
    schema: Dict[str, Any]
    run: Callable[[Dict[str, Any]], Any]


_REGISTRY: Dict[str, Tool] = {}


def register(tool: Tool) -> None:
    _REGISTRY[tool.name] = tool


def get(name: str) -> Tool:
    if name not in _REGISTRY:
        raise KeyError(f"Tool not registered: {name}")
    return _REGISTRY[name]


def all_tools() -> List[Tool]:
    return list(_REGISTRY.values())


def describe_for_role(role_tools: List[str]) -> str:
    lines = []
    for t in all_tools():
        if t.name in role_tools:
            lines.append(f"- {t.name}: {t.description}")
    return "\n".join(lines) if lines else "(no tools)"
