from typing import Dict, List, Set, Any


def topo_order(tasks: List[Dict[str, Any]]) -> List[str]:
    graph: Dict[str, List[str]] = {t["id"]: list(t.get("deps", [])) for t in tasks}
    order: List[str] = []
    visited: Set[str] = set()
    temp: Set[str] = set()

    def visit(n: str):
        if n in visited:
            return
        if n in temp:
            raise ValueError(f"Cycle detected at {n}")
        temp.add(n)
        for d in graph.get(n, []):
            if d in graph:
                visit(d)
        temp.remove(n)
        visited.add(n)
        order.append(n)

    for tid in graph:
        visit(tid)
    return order


def render_ascii(tasks: List[Dict[str, Any]], statuses: Dict[str, str]) -> str:
    lines = ["DAG:"]
    for t in tasks:
        deps = ",".join(t.get("deps", [])) or "-"
        st = statuses.get(t["id"], "PENDING")
        lines.append(f"  [{st:<16}] {t['id']} ({t['role']}) deps=[{deps}] :: {t['description']}")
    return "\n".join(lines)
