import json
import time
import hashlib
from typing import List, Dict, Any
from ..db import conn


def _fake_embed(text: str, dim: int = 16) -> List[int]:
    buckets = [0] * dim
    for tok in text.lower().split():
        h = int(hashlib.md5(tok.encode()).hexdigest(), 16)
        buckets[h % dim] += 1
    return buckets


def remember(agent_id: str, kind: str, content: str) -> int:
    emb = _fake_embed(content)
    cur = conn().execute(
        "INSERT INTO memories (agent_id, kind, content, embedding_json, created_at) VALUES (?, ?, ?, ?, ?)",
        (agent_id, kind, content, json.dumps(emb), time.time()),
    )
    return cur.lastrowid


def recall(agent_id: str, query: str, k: int = 5) -> List[Dict[str, Any]]:
    rows = conn().execute(
        "SELECT id, kind, content, created_at FROM memories WHERE agent_id = ? ORDER BY id DESC LIMIT 200",
        (agent_id,),
    ).fetchall()
    if not rows:
        return []
    q_tokens = set(query.lower().split())
    scored = []
    for r in rows:
        toks = set(r["content"].lower().split())
        overlap = len(q_tokens & toks)
        recency_bonus = 1.0 / (1.0 + (time.time() - r["created_at"]) / 60.0)
        score = overlap + recency_bonus * 0.5
        scored.append((score, dict(r)))
    scored.sort(key=lambda x: -x[0])
    return [m for _, m in scored[:k]]


class Scratchpad:
    def __init__(self):
        self._store: Dict[str, List[str]] = {}

    def append(self, agent_id: str, line: str) -> None:
        self._store.setdefault(agent_id, []).append(line)

    def get(self, agent_id: str) -> List[str]:
        return list(self._store.get(agent_id, []))

    def clear(self, agent_id: str) -> None:
        self._store.pop(agent_id, None)


scratchpad = Scratchpad()
