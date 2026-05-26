import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "workforce.db"
WORKSPACE_DIR = ROOT / "agent_workspace"
WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)

OPENAI_BASE_URL = "https://api.openai.com.proxy.chorus.com/v1"
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
MODEL = "gpt-5.2-codex"

SERPAPI_URL = "https://serpapi.com.proxy.chorus.com/search"
SERPAPI_API_KEY = os.environ.get("SERPAPI_API_KEY", "")

STUB_LLM = os.environ.get("STUB_LLM", "0") == "1"
MAX_STEPS = int(os.environ.get("MAX_STEPS", "8"))
