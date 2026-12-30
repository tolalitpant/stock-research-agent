import os
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from agent import agent, ollama_agent
from monitoring import scheduler

# One lock per model, so a slow Ollama request does not block Gemini.
locks = {"gemini": threading.Lock(), "ollama": threading.Lock()}


@asynccontextmanager
async def lifespan(app):
    stop = threading.Event()
    scheduler.start(stop)
    yield
    stop.set()


app = FastAPI(lifespan=lifespan)


@app.middleware("http")
async def require_extension_header(request: Request, call_next):
    # Blocks simple requests from other websites. This is not full authentication.
    # The dashboard is opened as a normal browser tab, which cannot send the header.
    is_dashboard = request.method == "GET" and request.url.path == "/dashboard"
    if not is_dashboard and request.headers.get("x-stock-agent") != "1":
        return JSONResponse({"detail": "Missing X-Stock-Agent header"}, status_code=403)
    return await call_next(request)


class ChatRequest(BaseModel):
    message: str
    provider: str = ""  # "gemini" or "ollama"; empty uses .env


@app.post("/chat")
def chat(request: ChatRequest):
    provider = (request.provider or os.getenv("LLM_PROVIDER", "gemini")).strip().lower()
    runner, model = agent, agent.MODEL
    if provider == "ollama":
        runner, model = ollama_agent, os.getenv("OLLAMA_MODEL", "llama3.2")
    else:
        provider = "gemini"
    if not locks[provider].acquire(blocking=False):
        return {"answer": f"{provider} is still working on your last question. Wait, or restart the backend.",
                "trace": [], "model": model}
    try:
        print(f"Chat started with {model}", flush=True)
        result = runner.run_agent(request.message)
        print(f"Chat finished with {model}", flush=True)
        # Added by code, so it does not depend on the model admitting a failure.
        last = {t["tool"]: t["result"].get("success") for t in result["trace"]}
        failed = [name for name, ok in last.items() if not ok]
        if failed:
            result["answer"] = (f"WARNING: incomplete result. Failed: {', '.join(failed)}.\n\n"
                                + result["answer"])
        return {**result, "model": model}
    finally:
        locks[provider].release()


@app.post("/reset")
def reset():
    held = [lock for lock in locks.values() if lock.acquire(blocking=False)]
    try:
        if len(held) < len(locks):
            return {"ok": False}  # a request is still running
        agent.history.clear()
        ollama_agent.history.clear()
        return {"ok": True}
    finally:
        for lock in held:
            lock.release()


@app.post("/alerts/{alert_id}/test")
def test_alert(alert_id: str):
    return {"ok": scheduler.test_trigger(alert_id)}


@app.get("/dashboard")
def dashboard():
    path = Path(__file__).resolve().parent.parent / "research_data" / "dashboard.html"
    if not path.exists():
        return JSONResponse({"detail": "No dashboard yet. Ask the agent to show it."}, 404)
    return FileResponse(path)


@app.get("/alerts")
def alerts():
    return scheduler.list_alerts()
