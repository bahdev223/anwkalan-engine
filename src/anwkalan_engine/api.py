"""Optional HTTP adapter; no pedagogical implementation is exposed yet."""
from fastapi import FastAPI
from . import __version__

app = FastAPI(title="ANW KALAN Engine", version=__version__)

@app.get("/health/live")
def live() -> dict:
    return {"status": "ok", "service": "engine", "version": __version__}

@app.get("/health/ready", status_code=503)
def ready() -> dict:
    return {"status": "not_ready", "reason": "domain extraction pending"}
