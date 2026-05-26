import subprocess
import sys
import tempfile
import os
from typing import Any, Dict
from .registry import Tool, register


def _run(args: Dict[str, Any]) -> Dict[str, Any]:
    code = args.get("code", "")
    timeout = int(args.get("timeout", 10))
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
        f.write(code)
        path = f.name
    try:
        proc = subprocess.run(
            [sys.executable, path],
            capture_output=True, text=True, timeout=timeout,
        )
        return {
            "returncode": proc.returncode,
            "stdout": proc.stdout[-4000:],
            "stderr": proc.stderr[-2000:],
        }
    except subprocess.TimeoutExpired:
        return {"error": "timeout", "timeout": timeout}
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


register(Tool(
    name="python_exec",
    description="Execute a Python snippet in a subprocess (requires human approval).",
    schema={
        "type": "object",
        "required": ["code"],
        "properties": {"code": {"type": "string"}, "timeout": {"type": "integer"}},
    },
    run=_run,
))
