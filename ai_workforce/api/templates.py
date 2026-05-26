from typing import List, Dict, Any
from html import escape


BASE_CSS = """
* { box-sizing: border-box; }
body { background: #0b0d10; color: #d8dee9; font-family: 'JetBrains Mono','Fira Code',Menlo,Consolas,monospace; margin: 0; padding: 0; }
header { background: linear-gradient(90deg, #11151a, #0b0d10); border-bottom: 1px solid #1f2630; padding: 14px 22px; display: flex; align-items: center; justify-content: space-between; }
header h1 { margin: 0; font-size: 16px; letter-spacing: 1px; color: #88c0d0; }
header .meta { font-size: 12px; color: #6b7785; }
main { padding: 18px 22px; display: grid; grid-template-columns: 1fr 1fr; gap: 18px; }
.section { background: #11151a; border: 1px solid #1f2630; border-radius: 6px; padding: 14px 16px; }
.section h2 { font-size: 12px; text-transform: uppercase; letter-spacing: 2px; color: #a3be8c; margin: 0 0 10px; }
table { width: 100%; border-collapse: collapse; font-size: 12px; }
th, td { padding: 6px 8px; border-bottom: 1px solid #1a2129; text-align: left; vertical-align: top; }
th { color: #81a1c1; font-weight: 600; }
pre { background: #0a0c0f; border: 1px solid #1a2129; border-radius: 4px; padding: 10px; font-size: 12px; color: #d8dee9; overflow-x: auto; white-space: pre-wrap; }
.badge { display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 10px; letter-spacing: 1px; }
.b-PENDING { background: #2e3440; color: #d8dee9; }
.b-RUNNING { background: #5e81ac; color: #eceff4; }
.b-WAITING_APPROVAL { background: #d08770; color: #2e3440; }
.b-DONE { background: #a3be8c; color: #2e3440; }
.b-FAILED { background: #bf616a; color: #eceff4; }
.b-PLANNING { background: #ebcb8b; color: #2e3440; }
.b-APPROVED { background: #a3be8c; color: #2e3440; }
.b-REJECTED { background: #bf616a; color: #eceff4; }
.flex { display: flex; gap: 12px; align-items: center; }
.dot { width: 8px; height: 8px; border-radius: 50%; background: #a3be8c; display: inline-block; margin-right: 6px; box-shadow: 0 0 6px #a3be8c; }
.muted { color: #6b7785; }
form { display: flex; gap: 8px; margin-bottom: 10px; }
input[type=text], select { background: #0a0c0f; border: 1px solid #1f2630; color: #d8dee9; padding: 6px 8px; border-radius: 4px; font-family: inherit; font-size: 12px; flex: 1; }
button { background: #5e81ac; border: none; color: #eceff4; padding: 6px 14px; border-radius: 4px; font-family: inherit; font-size: 12px; cursor: pointer; }
button:hover { background: #81a1c1; }
"""


def page(title: str, body: str, refresh: int = 2) -> str:
    return f"""<!doctype html>
<html><head>
<meta charset="utf-8"><meta http-equiv="refresh" content="{refresh}">
<title>{escape(title)}</title><style>{BASE_CSS}</style></head>
<body>
<header>
  <h1><span class="dot"></span>AI WORKFORCE OS</h1>
  <div class="meta">multi-agent execution platform &middot; auto-refresh {refresh}s</div>
</header>
<main>{body}</main>
</body></html>"""


def render_dashboard(state: Dict[str, Any]) -> str:
    agents = state.get("agents", [])
    goals = state.get("goals", [])
    approvals = state.get("approvals", [])
    logs = state.get("logs", [])
    mode = state.get("mode", "?")

    agent_rows = "".join(
        f"<tr><td>{escape(a['id'])}</td><td>{escape(a['role'])}</td><td>{escape(a['name'])}</td><td>{escape(a['model'])}</td></tr>"
        for a in agents
    ) or "<tr><td colspan='4' class='muted'>no agents yet</td></tr>"

    goal_rows = "".join(
        f"<tr><td>{escape(g['id'])}</td>"
        f"<td>{escape(g['text'][:80])}</td>"
        f"<td><span class='badge b-{escape(g['status'])}'>{escape(g['status'])}</span></td></tr>"
        for g in goals
    ) or "<tr><td colspan='3' class='muted'>no goals submitted</td></tr>"

    appr_rows = "".join(
        f"<tr><td>{escape(a['id'])}</td><td>{escape(a['tool'])}</td>"
        f"<td><pre style='margin:0;max-width:240px;'>{escape(str(a['args'])[:160])}</pre></td>"
        f"<td><span class='badge b-{escape(a['status'])}'>{escape(a['status'])}</span></td></tr>"
        for a in approvals
    ) or "<tr><td colspan='4' class='muted'>no approvals pending</td></tr>"

    log_lines = "\n".join(escape(l) for l in logs[-30:]) or "(no log lines yet)"

    dag_block = ""
    for g in goals[:3]:
        if g.get("dag_ascii"):
            dag_block += f"<pre>{escape(g['dag_ascii'])}</pre>"
    if not dag_block:
        dag_block = "<div class='muted'>no active DAGs</div>"

    body = f"""
<section class="section" style="grid-column: span 2;">
  <h2>operator console &mdash; mode: {escape(mode)}</h2>
  <form method="post" action="/ui/goal">
    <input type="text" name="text" placeholder="Submit a goal, e.g. 'Find 5 SaaS competitors to Notion and draft outreach emails'" />
    <button type="submit">Dispatch</button>
  </form>
  <form method="post" action="/ui/agent">
    <input type="text" name="name" placeholder="Agent name (e.g. Riley)" />
    <select name="role">
      <option>Manager</option><option>Researcher</option><option>Developer</option><option>SDR</option><option>Analyst</option>
    </select>
    <button type="submit">Hire</button>
  </form>
</section>

<section class="section">
  <h2>agents &mdash; {len(agents)} active</h2>
  <table><thead><tr><th>id</th><th>role</th><th>name</th><th>model</th></tr></thead>
  <tbody>{agent_rows}</tbody></table>
</section>

<section class="section">
  <h2>goals &mdash; {len(goals)} total</h2>
  <table><thead><tr><th>id</th><th>text</th><th>status</th></tr></thead>
  <tbody>{goal_rows}</tbody></table>
</section>

<section class="section">
  <h2>task dag</h2>
  {dag_block}
</section>

<section class="section">
  <h2>approvals &mdash; {len([a for a in approvals if a['status']=='PENDING'])} pending</h2>
  <table><thead><tr><th>id</th><th>tool</th><th>args</th><th>status</th></tr></thead>
  <tbody>{appr_rows}</tbody></table>
</section>

<section class="section" style="grid-column: span 2;">
  <h2>recent log lines</h2>
  <pre>{log_lines}</pre>
</section>
"""
    return page("AI Workforce OS", body)
