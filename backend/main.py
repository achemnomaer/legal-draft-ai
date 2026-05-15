"""LegalDraft AI — FastAPI entrypoint."""
from __future__ import annotations

import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv

load_dotenv()  # noqa: E402 — must run before importing routers

from fastapi import FastAPI, Request  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402

from .db import get_engine  # noqa: E402
from .generation.router import router as generation_router  # noqa: E402
from .ingestion.router import router as ingestion_router  # noqa: E402
from .learning.router import router as learning_router  # noqa: E402
from .rag.router import router as rag_router  # noqa: E402


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Replaces the deprecated ``@app.on_event("startup")`` decorator.

    Required for FastAPI >= 0.110; the old ``on_event`` hook is removed in
    upcoming releases.
    """
    # Eagerly create the SQLite schema so the first request isn't slow.
    get_engine()
    yield


app = FastAPI(
    title="LegalDraft AI",
    description=(
        "Ingest messy legal documents, run RAG over them, generate grounded "
        "drafts with citations, and learn from operator edits."
    ),
    version="0.1.0",
    lifespan=lifespan,
)


# CORS
_frontend = os.getenv("FRONTEND_ORIGIN", "http://localhost:3000")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[_frontend, "http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def _unhandled(_: Request, exc: Exception):  # pragma: no cover
    """Return JSON ``{"error": "..."}`` for any unhandled exception."""
    return JSONResponse(status_code=500, content={"error": str(exc)})


@app.get("/health")
def health() -> dict:
    """Liveness probe with current provider info."""
    return {
        "ok": True,
        "provider": os.getenv("LLM_PROVIDER", "groq"),
    }


app.include_router(ingestion_router)
app.include_router(rag_router)
app.include_router(generation_router)
app.include_router(learning_router)
