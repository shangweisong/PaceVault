"""Interactive launcher and a session-scoped MCP tool with one fixed output path."""
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from contextlib import closing

HERE = Path(__file__).resolve().parent
vault = runpy.run_path(str(HERE / "sync.py"))
PYTHON = sys.executable


def validate(p, revision, week, day):
    if str(vault["today"]()) != day:
        raise ValueError("Snapshot expired. Refresh before planning.")
    if not isinstance(p, dict) or p.get("week") != week:
        raise ValueError("Use target_week from overview.")
    vault["validate_plan"](p, revision, week)


def serve(path, revision, week, day):
    schema = json.loads((HERE / "coach/plan.schema.json").read_text())
    tool = dict(name="stage_plan", inputSchema=schema,
                description="Stage or replace the agreed week for local review after /exit. Does not accept it.")
    for line in sys.stdin:
        msg = json.loads(line)
        if "id" not in msg:
            continue
        reply = dict(jsonrpc="2.0", id=msg["id"])
        method = msg.get("method")
        params = msg.get("params", {})
        if method == "initialize":
            reply["result"] = dict(protocolVersion="2025-06-18", capabilities={"tools": {}},
                                   serverInfo=dict(name="pacevault", version="1.0"))
        elif method == "ping":
            reply["result"] = {}
        elif method == "tools/list":
            reply["result"] = {"tools": [tool]}
        elif method == "tools/call" and params.get("name") == tool["name"]:
            p = params.get("arguments")
            try:
                validate(p, revision, week, day)
                with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
                    f.write(json.dumps(p, ensure_ascii=False).encode())
                os.replace(f.name, path)
                text, error = "Staged. Use /exit to review and confirm in Terminal.", False
            except (ValueError, TypeError, OSError) as exc:
                text, error = str(exc) if isinstance(exc, ValueError) else "Cannot stage plan.", True
            reply["result"] = dict(content=[dict(type="text", text=text)], isError=error)
        else:
            reply["error"] = dict(code=-32601, message="Method not found")
        print(json.dumps(reply), flush=True)


def launch(prompt):
    folder = Path.cwd()
    meta = json.loads(subprocess.check_output([PYTHON, "-I", "query.py", "overview"]))
    revision, week, day = meta["revision"], meta["target_week"], meta["as_of"]
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        path = Path(tmp) / "pending.json"
        args = ["-I", str(HERE / "coach_session.py"), "--serve", str(path), str(revision), week, day]
        config = ("mcp_servers.pacevault={command=" + json.dumps(PYTHON, ensure_ascii=False)
                  + ",args=" + json.dumps(args, ensure_ascii=False)
                  + ',default_tools_approval_mode="approve"}')
        instructions = (
            "Follow AGENTS.md. Start with overview and seven days. Show proposed plans as a "
            "dated Monday-Sunday table. After explicit user agreement call the PaceVault "
            "stage_plan tool with the agreed plan, then tell the user to /exit to confirm. "
            "Never import or write files directly. User request: "
        )
        result = subprocess.run(["codex", "-c", config, "--sandbox", "read-only",
                                 "--ask-for-approval", "never", "--", instructions + prompt])
        if result.returncode:
            return result.returncode
        if not path.exists():
            return 0
        p = json.loads(vault["readfile"](path, 32768))
        validate(p, revision, week, day)
        print(vault["weekly_markdown"](p)[1])
        try:
            answer = input("Accept this week and generate reports? [y/N] ")
        except EOFError:
            answer = ""
        if answer.strip().lower() not in ("yes", "y"):
            print("Discarded staged plan. No changes saved.")
            return 0
        validate(p, revision, week, day)
        root = vault["ROOT"]
        with closing(vault["connect"](root)) as db:
            with db:
                db.execute("BEGIN IMMEDIATE")
                vault["plan"](db, p)
            print("Accepted plan revision", revision + 1)
            with db:
                db.execute("BEGIN")
                end = vault["today"]()
                vault["write_reports"](root, vault["report"](db, end, lap_days=28))
                vault["prepare"](db, end, folder)
    return 0


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) == 6 and sys.argv[1] == "--serve":
        serve(Path(sys.argv[2]), int(sys.argv[3]), *sys.argv[4:])
    else:
        try:
            sys.exit(launch(sys.argv[1]))
        except ValueError as exc:
            sys.exit(f"Stopped: {exc}")
