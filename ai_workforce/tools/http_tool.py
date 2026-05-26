import httpx
from typing import Any, Dict
from .registry import Tool, register


def _run(args: Dict[str, Any]) -> Dict[str, Any]:
    method = (args.get("method") or "GET").upper()
    url = args["url"]
    headers = args.get("headers") or {}
    body = args.get("body")
    try:
        with httpx.Client(timeout=15) as c:
            r = c.request(method, url, headers=headers, content=body)
        return {"status": r.status_code, "text": r.text[:4000]}
    except Exception as e:
        return {"error": str(e)}


register(Tool(
    name="http_request",
    description="Make an HTTP request. method GET/POST/etc. Non-GET requires approval.",
    schema={
        "type": "object",
        "required": ["url"],
        "properties": {
            "url": {"type": "string"},
            "method": {"type": "string"},
            "headers": {"type": "object"},
            "body": {"type": "string"},
        },
    },
    run=_run,
))
