"""Reader-only MinerU app: T4 GPU and CPU, same proxy contract as the box.

The full box starts MinerU before the 9B, but the pipeline waits for all engines
before it dispatches any block. This app isolates the reader so it can boot in
parallel with the 9B and serve table crops while the VLM engine loads.

Deploy:
    MODAL_PROFILE=hanna ~/.local/share/hanna/modal-venv/bin/modal deploy deploy/modal_readers.py

Smoke:
    curl -H "X-HANNA-Key: $HANNA_KEY" <url>/ready
    curl -H "X-HANNA-Key: $HANNA_KEY" -F file=@crop.jpg <url>/parse/mineru?tier=standard
"""

import asyncio
import os
import threading
import time
from pathlib import Path

import modal

# Reuse the box image, models volume and secrets: the build is cached and the
# reader must be the same MinerU version and weights as the reference.
import modal_box as box

# The deploy uploads only the entrypoint file; add the shared module so the
# container can import the image, volume, ports and process helpers.
READER_IMAGE = box.IMAGE.add_local_python_source("modal_box")

app = modal.App("hanna-readers")

_PORTS = box.PORTS
_MODE: str = "cpu"


def _authorise(key: str | None, request) -> None:
    expected = os.environ.get("HANNA_KEY", "")
    given = key
    if not given:
        header = request.headers.get("authorization", "")
        if header.lower().startswith("bearer "):
            given = header[7:]
    if not expected or given != expected:
        from fastapi import HTTPException

        raise HTTPException(401, "chave inválida")


def _active() -> tuple[str, ...]:
    return ("mineru", "mineru_vlm") if _MODE == "t4" else ("mineru",)


def _state() -> dict:
    now = time.time()
    engines = {}
    for name in _active():
        ok = box._probe(name)
        problem = box._degraded(name)
        if ok and not problem and box.READY_AT[name] is None:
            box.READY_AT[name] = round(now - (box.BOOTED_AT or now), 1)
        engines[name] = {
            "ready": ok and not problem,
            "port": _PORTS[name],
            "ready_after_s": box.READY_AT[name],
            "problem": problem,
            "tail": list(box.LOGS[name])[-15:],
        }
    return {
        "gpu": box._gpu_line(),
        "elapsed_s": round(now - box.BOOTED_AT, 1) if box.BOOTED_AT else None,
        "ready": all(e["ready"] for e in engines.values()),
        "engines": engines,
    }


from fastapi import FastAPI, File, Header, HTTPException, Request, UploadFile  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402

web = FastAPI(title="HANNA readers")


@web.get("/healthz")
async def healthz():
    return {"ok": True, "reader": _MODE}


@web.get("/warm")
async def warm(request: Request, x_hanna_key: str | None = Header(default=None)):
    _authorise(x_hanna_key, request)
    state = _state()
    if state["ready"]:
        return {"ready": True, "elapsed_s": state["elapsed_s"], "gpu": state["gpu"]}
    return JSONResponse(
        {"ready": False,
         "engines": {k: v["ready"] for k, v in state["engines"].items()},
         "elapsed_s": state["elapsed_s"]},
        status_code=202,
    )


@web.get("/ready")
async def ready(request: Request, x_hanna_key: str | None = Header(default=None)):
    _authorise(x_hanna_key, request)
    return _state()


def _run_mineru(image_bytes: bytes, tier: str) -> dict:
    import tempfile

    from mineru.parser.api_client import MinerUApiParser

    started = time.time()
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "card.jpg"
        source.write_bytes(image_bytes)
        parser = MinerUApiParser(api_url=f"http://127.0.0.1:{_PORTS['mineru']}", tier=tier)
        markdown = parser.parse(source).markdown()
    return {"reader": "mineru", "tier": tier,
            "seconds": round(time.time() - started, 1), "ok": bool(markdown),
            "markdown": markdown[:200000], "stored": False}


@web.post("/parse/mineru")
async def parse_mineru_route(
    request: Request,
    file: UploadFile = File(...),
    tier: str = box.MINERU_READER_TIER,
    x_hanna_key: str | None = Header(default=None),
):
    _authorise(x_hanna_key, request)
    if not box._probe("mineru"):
        raise HTTPException(503, "MinerU ainda a carregar")
    data = await file.read()
    return await asyncio.to_thread(_run_mineru, data, tier)


def _boot(mode: str):
    global _MODE
    _MODE = mode
    box.BOOTED_AT = time.time()
    print(f"[readers] {mode} gpu at boot: {box._gpu_line()}", flush=True)
    env = {**os.environ, "MINERU_HOME": str(box._mineru_home())}

    def boot():
        if mode == "t4":
            keyless = {k: v for k, v in os.environ.items() if k != "VLLM_API_KEY"}
            box._start("mineru_vlm", [
                "vllm", "serve", box.MINERU_VLM_PATH,
                "--host", "127.0.0.1", "--port", str(_PORTS["mineru_vlm"]),
                "--served-model-name", box.MINERU_VLM_SERVED,
                "--max-model-len", "8192",
                "--kv-cache-memory-bytes", "2147483648",
                "--gpu-memory-utilization", "0.35",
                "--mm-processor-cache-gb", "0",
                "--dtype", "float16",
                "--trust-remote-code",
            ], env=keyless)
            box._await("mineru_vlm", 300)
            box._start("mineru", [
                "mineru-api",
                "--host", "127.0.0.1", "--port", str(_PORTS["mineru"]),
                "--tier", box.MINERU_TIER,
                "--preload-models",
                "--vlm-server-url", f"http://127.0.0.1:{_PORTS['mineru_vlm']}/v1",
                "--vlm-model", box.MINERU_VLM_SERVED,
                "--concurrency", str(box.MINERU_CONCURRENCY),
                "--retention-seconds", "0",
                "--upload-dir", "/tmp/mineru/uploads",
            ], env=env)
            box._await("mineru", 600)
        else:
            # No --vlm-server-url: MinerU's CPU backend (llama-cpp) runs the VLM.
            box._start("mineru", [
                "mineru-api",
                "--host", "127.0.0.1", "--port", str(_PORTS["mineru"]),
                "--tier", "standard",
                "--preload-models",
                "--concurrency", str(box.MINERU_CONCURRENCY),
                "--retention-seconds", "0",
                "--upload-dir", "/tmp/mineru/uploads",
            ], env=env)
            box._await("mineru", 900)

    threading.Thread(target=boot, daemon=True).start()
    print(f"[readers] {mode} proxy ready, MinerU booting", flush=True)
    return web


@app.function(
    image=READER_IMAGE,
    gpu="T4",
    cpu=8,
    memory=32768,
    volumes={"/models": box.models},
    secrets=[box.shared_key, box.vllm_key],
    max_containers=1,
    timeout=2 * 3600,
    scaledown_window=300,
)
@modal.concurrent(max_inputs=8)
@modal.asgi_app()
def t4():
    return _boot("t4")


@app.function(
    image=READER_IMAGE,
    cpu=8,
    memory=32768,
    volumes={"/models": box.models},
    secrets=[box.shared_key],
    max_containers=1,
    timeout=2 * 3600,
    scaledown_window=300,
)
@modal.concurrent(max_inputs=8)
@modal.asgi_app()
def cpu():
    return _boot("cpu")
