"""Local cross-platform commands. Bootstrap with uv run --no-project --python 3.12 scripts/manage.py setup."""
import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
WIN = os.name == "nt"
PYTHON = ROOT / ".venv" / ("Scripts/python.exe" if WIN else "bin/python")
NPM = shutil.which("npm.cmd" if WIN else "npm") or "npm"
HIDDEN = subprocess.CREATE_NO_WINDOW if WIN else 0


def run(args, cwd=ROOT, env=None):
    subprocess.run(list(map(str,args)), cwd=cwd, env=env, check=True)


def setup():
    if not PYTHON.exists():
        if shutil.which("uv"):
            run(["uv","venv","--python","3.12",".venv"])
        else:
            run([sys.executable,"-m","venv",".venv"])
    if shutil.which("uv"):
        run(["uv","pip","install","-p",PYTHON,"-r","backend/requirements.txt"])
    else:
        run([PYTHON,"-m","pip","install","-r","backend/requirements.txt"])
    run([NPM,"ci"],FRONTEND)


def serve(stack, args, cwd, env, port):
    proc=subprocess.Popen(list(map(str,args)),cwd=cwd,env=env,creationflags=HIDDEN)
    def stop():
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
    stack.callback(stop)
    for _ in range(90):
        if proc.poll() is not None:
            raise RuntimeError(f"Process exited before port {port} was ready.")
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health",timeout=2) as response:
                if json.load(response).get("status")=="ok":
                    return
        except OSError:
            time.sleep(1)
    raise RuntimeError(f"Service on port {port} did not become healthy.")


def servers(stack, env, api_port, web_port):
    env.update(BACKEND_URL=f"http://127.0.0.1:{api_port}",PLAYWRIGHT_BASE_URL=f"http://127.0.0.1:{web_port}")
    serve(stack,[PYTHON,"-m","uvicorn","backend.main:app","--host","127.0.0.1","--port",api_port,"--no-access-log"],ROOT,env,api_port)
    serve(stack,["node","node_modules/next/dist/bin/next","start","-H","127.0.0.1","-p",web_port],FRONTEND,env,web_port)


def main():
    parser=argparse.ArgumentParser(description="CreditGuard developer commands")
    parser.add_argument("action",choices=["setup","dev","test","benchmark","reset"])
    action=parser.parse_args().action
    if action=="setup":
        setup()
        return
    if not PYTHON.exists():
        parser.error("Run the setup command first.")
    env=dict(os.environ,NEXT_TELEMETRY_DISABLED="1",LANGSMITH_TRACING="false",LANGCHAIN_TRACING_V2="false")
    if action=="test":
        base=Path(os.getenv("LOCALAPPDATA",tempfile.gettempdir()))/"CreditGuardAI"/"qa"
        base.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=base) as tmp, ExitStack() as stack:
            env.update(CG_DB_PATH=str(Path(tmp)/"suite.sqlite3"),CG_MODEL_PROVIDER="offline")
            run([PYTHON,"-m","pytest","backend/tests","evaluation/test_metrics.py","-q","--basetemp",str(Path(tmp)/"pytest")],env=env)
            for command in ("lint","typecheck","build"):
                run([NPM,"run",command],FRONTEND,env)
            servers(stack,env,int(env.get("CG_TEST_API_PORT","8453")),int(env.get("CG_TEST_WEB_PORT","3433")))
            run([NPM,"run","e2e"],FRONTEND,env)
    elif action=="benchmark":
        run([PYTHON,"evaluation/run_evaluation.py"],env=env)
    elif action=="reset":
        run([PYTHON,"-m","backend.reset_demo"],env=env)
    else:
        run([NPM,"run","build"],FRONTEND,env)
        web=int(env.get("CG_WEB_PORT","3432"))
        with ExitStack() as stack:
            servers(stack,env,int(env.get("CG_API_PORT","8452")),web)
            print(f"CreditGuard is ready at http://127.0.0.1:{web}. Press Ctrl+C to stop.",flush=True)
            try:
                while True:
                    time.sleep(1)
            except KeyboardInterrupt:
                pass


if __name__=="__main__":
    main()

