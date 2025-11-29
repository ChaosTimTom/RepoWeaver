import argparse
import asyncio
import json
import os
import threading
import time
import webbrowser
from typing import Dict, List

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from bootstrap import run_bootstrap
from logger import get_logger
from patch_engine import PatchEngine
from rag_engine import RagEngine
from graph_engine import GraphEngine
from paths import get_config_path

LOG = get_logger()

app = FastAPI(title="RepoWeaver API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

BOOT_STATUS: Dict[str, object] = run_bootstrap()
CONFIG_PATH = get_config_path()

rag = RagEngine()
graph = GraphEngine()
current_repo = ""


class IngestRequest(BaseModel):
    path: str


class ChatRequest(BaseModel):
    message: str
    mode: str = "explain"
    repo_path: str
    history: List[dict] = []


class PatchRequest(BaseModel):
    patches: List[dict]
    repo_path: str


@app.on_event("startup")
async def on_startup():
    app.extra = getattr(app, "extra", {})
    app.extra["monitor_running"] = True
    loop = asyncio.get_event_loop()
    loop.create_task(_ollama_monitor())


@app.on_event("shutdown")
async def on_shutdown():
    app.extra["monitor_running"] = False


async def _ollama_monitor():
    while app.extra.get("monitor_running", False):
        from bootstrap import check_ollama_running  # local import avoid cycle

        running = check_ollama_running()
        BOOT_STATUS["ollama_running"] = running
        if not running and BOOT_STATUS.get("ollama_in_path"):
            LOG.warning("Ollama stopped. Attempting restart...")
            BOOT_STATUS.update(run_bootstrap(force=True))
        await asyncio.sleep(10)


def _validate_repo_path(repo_path: str) -> str:
    if not os.path.isabs(repo_path):
        raise HTTPException(status_code=400, detail="Repository path must be absolute.")
    if not os.path.exists(repo_path):
        raise HTTPException(status_code=400, detail="Repository path does not exist.")
    return os.path.abspath(repo_path)


@app.get("/api/status")
async def api_status():
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as fh:
            config = json.load(fh)
    except (FileNotFoundError, json.JSONDecodeError):
        config = {}
    return {"bootstrap": BOOT_STATUS, "config": config}


@app.post("/api/bootstrap")
async def api_bootstrap():
    global BOOT_STATUS
    BOOT_STATUS = run_bootstrap(force=True)
    return {"bootstrap": BOOT_STATUS}


@app.post("/api/ingest")
async def ingest(request: IngestRequest):
    global current_repo
    repo_path = _validate_repo_path(request.path)
    current_repo = repo_path
    LOG.info("Ingesting repository %s", repo_path)
    rag.ingest_repo(repo_path)
    graph.build_graph(repo_path)
    return {"status": "success", "message": f"Ingested {repo_path}"}


@app.post("/api/chat")
async def chat(request: ChatRequest):
    repo_path = _validate_repo_path(request.repo_path)
    if repo_path != current_repo:
        LOG.warning("Chat repo mismatch. Expected %s got %s", current_repo, repo_path)

    context_chunks = rag.search(request.message, n_results=5)
    context_text = "\n\n".join(
        [f"File: {c['metadata']['path']}\nContent:\n{c['content']}" for c in context_chunks]
    )

    system_prompt = f"""You are RepoWeaver, a local repository-aware engineer.
Use ONLY the provided context when reasoning.

Context:
{context_text}

Mode: {request.mode}

- If writing code, output complete file OR a unified diff patch using the JSON schema.
- Never hallucinate files that do not exist.
- Never modify code outside the repo root.
"""

    if request.mode == "patch":
        system_prompt += """
Output JSON ONLY in this format:
{
  "intent": "apply_patch",
  "patches": [
    {
      "path": "src/login.js",
      "unified_diff": "--- original\\n+++ new\\n@@ ..."
    }
  ],
  "notes": "explanation"
}
"""

    messages = [{"role": "system", "content": system_prompt}]
    clean_history = [
        {"role": m["role"], "content": m["content"]}
        for m in request.history
        if "role" in m and "content" in m
    ]
    messages.extend(clean_history)
    messages.append({"role": "user", "content": request.message})

    try:
        import ollama

        response = ollama.chat(model="qwen2.5-coder:14b", messages=messages)
        content = response["message"]["content"]
        return {"response": content}
    except Exception as exc:
        LOG.error("Chat failed: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/apply")
async def apply_patches(request: PatchRequest):
    repo_path = _validate_repo_path(request.repo_path)
    patcher = PatchEngine(repo_path)
    result = patcher.apply_patches(request.patches)
    return result


FRONTEND_DIST = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    "frontend",
    "dist",
)

if os.path.exists(FRONTEND_DIST):
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="static")
else:
    LOG.warning("Frontend dist not found at %s", FRONTEND_DIST)


@app.exception_handler(404)
async def custom_404_handler(request: Request, exc):
    index_path = os.path.join(FRONTEND_DIST, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return JSONResponse(status_code=404, content={"detail": "Not Found"})


def open_browser():
    time.sleep(1.5)
    webbrowser.open("http://localhost:19191")


def main(argv: List[str] = None):
    parser = argparse.ArgumentParser(description="RepoWeaver server")
    parser.add_argument("--bootstrap", action="store_true", help="Run bootstrap and exit")
    parser.add_argument("--pull-models", action="store_true", help="Force model pull")
    args = parser.parse_args(argv)

    if args.bootstrap or args.pull_models:
        result = run_bootstrap(force=True)
        print(json.dumps(result, indent=2))
        return

    import uvicorn

    threading.Thread(target=open_browser, daemon=True).start()
    uvicorn.run(app, host="127.0.0.1", port=19191)


if __name__ == "__main__":
    main()
