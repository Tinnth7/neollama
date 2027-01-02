"""Talking to llama-server."""
import json, os, random, time, urllib.request

from .config import config


URL = os.environ.get("LLAMA_URL", "http://127.0.0.1:8080")
MODEL = os.path.basename(os.environ.get("AI_MODEL", "model"))


def ask(messages, on_text=None, regen=False, limit=800, stats=None, on_think=None, think=None):
    thinking = config["thinking"] if think is None else think
    body = {"messages": messages, "stream": True,
            "max_tokens": limit * 3 if thinking else limit,
            "stream_options": {"include_usage": True},   # token counts for the web page
            "temperature": 0.8 if regen else 0,
            "chat_template_kwargs": {"enable_thinking": thinking}}
    if regen:
        body["seed"] = random.randrange(1_000_000)  # so the answer can differ
    req = urllib.request.Request(URL + "/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    reply, chunks, first = "", 0, None
    with urllib.request.urlopen(req) as res:
        for raw in res:           # the answer arrives piece by piece
            raw = raw.decode().strip()
            if not raw.startswith("data:") or raw.endswith("[DONE]"):
                continue
            data = json.loads(raw[5:])
            timings = data.get("timings") or {}
            if stats is not None:
                stats.update({k: timings[k] for k in ("prompt_n", "prompt_ms", "prompt_per_second",
                                                      "predicted_ms") if k in timings})
            speed = timings.get("predicted_per_second")
            if speed and stats is not None:     # llama.cpp's own speed figure
                stats["speed"] = speed
            if data.get("usage") and stats is not None:
                stats.update({k: data["usage"].get(k, 0) for k in ("prompt_tokens", "completion_tokens")})
            delta = (data.get("choices") or [{}])[0].get("delta") or {}
            if delta.get("reasoning_content") and on_think:
                on_think(delta["reasoning_content"])
            piece = delta.get("content") or ""
            if piece:
                first = first or time.time()
                chunks += 1
                reply += piece
                if on_text:
                    on_text(piece)
    if stats is not None and "speed" not in stats and first and chunks > 1 and time.time() > first:
        stats["speed"] = (chunks - 1) / (time.time() - first)   # rough estimate
    return reply


def wait_for_server():
    for _ in range(120):
        try:
            urllib.request.urlopen(URL + "/health", timeout=2)
            return
        except OSError:           # not up yet, or 503 while the model loads
            time.sleep(1)
    raise OSError("llama-server did not become ready")
