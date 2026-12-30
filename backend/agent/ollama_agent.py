"""Same agent loop as agent.py, using a local Ollama model."""
import json
import os

import requests

from .agent import MAX_STEPS, all_schemas, guard, source, system_prompt

history = []


def run_agent(message):
    url = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434") + "/api/chat"
    model = os.getenv("OLLAMA_MODEL", "llama3.2")
    trace = []
    schemas = all_schemas()
    turn = history + [{"role": "user", "content": message}]

    for step in range(1, MAX_STEPS + 1):
        try:
            response = requests.post(url, timeout=300, json={
                "model": model,
                "messages": [{"role": "system", "content": system_prompt()}] + turn,
                "tools": [{"type": "function", "function": s} for s in schemas],
                "stream": False,
                "options": {"num_ctx": 16384, "temperature": 0},
            })
            response.raise_for_status()
            reply = response.json()["message"]
        except (requests.RequestException, ValueError, KeyError) as exc:
            print(f"Ollama error: {exc}", flush=True)
            return {"answer": "Ollama call failed. Is Ollama running and the model pulled?", "trace": trace}

        turn.append(reply)
        calls = reply.get("tool_calls")
        if not calls:
            history[:] = turn
            return {"answer": reply.get("content") or "Ollama returned an empty reply.", "trace": trace}

        for call in calls:
            name = call["function"]["name"]
            args = call["function"].get("arguments") or {}
            result = guard(name, args)
            trace.append({"step": step, "source": source(name), "tool": name, "args": args, "result": result})
            turn.append({"role": "tool", "tool_name": name, "content": json.dumps(result)})

    return {"answer": f"Stopped after {MAX_STEPS} steps without a final answer.", "trace": trace}
