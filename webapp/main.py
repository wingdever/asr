from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .db import init_db
from .routers import annotations, audios, imports, recordings
from .settings import PROJECT_ROOT

app = FastAPI(title="Audio-Text DB", version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def _startup():
    init_db()


app.include_router(audios.router)
app.include_router(annotations.router)
app.include_router(imports.router)
app.include_router(recordings.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}


frontend_dir = PROJECT_ROOT / "webapp" / "frontend"
if frontend_dir.exists():
    app.mount(
        "/",
        StaticFiles(directory=str(frontend_dir), html=True),
        name="frontend",
    )
else:
    print(f"[warn] frontend dir not found: {frontend_dir}")