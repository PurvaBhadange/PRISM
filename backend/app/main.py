"""
PRISM FastAPI Application Entry Point
Exposes high-performance, hardened REST APIs for surveillance monitoring, graph analytics, and case management.
"""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncGenerator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from backend.app.api.admin import admin_router
from backend.app.api.auth import auth_router
from backend.app.api.endpoints import router
from backend.app.core.middleware import SecurityHardeningMiddleware
from backend.app.core.security import get_prism_secret_key
from backend.app.data_store import store

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("PRISM.API")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Load datasets, graph topology, and model specifications on application startup."""
    logger.info("Initializing PRISM backend and loading datasets into memory...")
    # Verify/initialize server secret key
    get_prism_secret_key()
    store.load()
    logger.info("PRISM backend ready for sub-millisecond query execution.")
    yield
    logger.info("Shutting down PRISM backend.")


# Conditional OpenAPI documentation
enable_docs = os.getenv("PRISM_ENABLE_DOCS", "0").strip() == "1"

app = FastAPI(
    title="PRISM Financial Crime Intelligence API",
    description="Predictive Risk Intelligence & Suspicious Transaction Monitoring Subsystem.",
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs" if enable_docs else None,
    redoc_url="/redoc" if enable_docs else None,
    openapi_url="/openapi.json" if enable_docs else None,
)

# Global 500 error handler: Sanitizes unhandled exceptions to prevent stack trace leaks
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    correlation_id = getattr(request.state, "correlation_id", "unknown")
    logger.exception(f"Unhandled server error [correlation_id={correlation_id}]: {exc}")
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "correlation_id": correlation_id,
        },
    )

# Security and hardening middleware
app.add_middleware(SecurityHardeningMiddleware)

# CORS: Only enabled if PRISM_CORS_ORIGINS is explicitly configured (no wildcard with credentials)
allowed_origins_env = os.getenv("PRISM_CORS_ORIGINS", "")
if allowed_origins_env.strip():
    origins = [origin.strip() for origin in allowed_origins_env.split(",") if origin.strip() and origin.strip() != "*"]
    if origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["*"],
        )

# Register API Routers
app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(router)

# Optional Static Frontend Serving with SPA Fallback
if os.getenv("PRISM_SERVE_FRONTEND", "0").strip() == "1":
    dist_dir = (Path(__file__).resolve().parent.parent.parent / "frontend/dist").resolve()
    if dist_dir.exists():
        from fastapi.staticfiles import StaticFiles
        app.mount("/assets", StaticFiles(directory=str(dist_dir / "assets")), name="assets")

        @app.get("/{full_path:path}")
        async def serve_spa(full_path: str):
            if ".." in full_path or full_path.startswith("/") or "\\" in full_path or "%2e" in full_path.lower():
                raise HTTPException(status_code=403, detail="Access denied")

            base = dist_dir.resolve()
            try:
                target = (dist_dir / full_path).resolve()
            except Exception:
                raise HTTPException(status_code=403, detail="Access denied")

            if not target.is_relative_to(base):
                raise HTTPException(status_code=403, detail="Access denied")

            if target.is_file():
                return FileResponse(target)

            if target.suffix:
                raise HTTPException(status_code=404, detail="File not found")

            return FileResponse(base / "index.html")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.app.main:app", host="127.0.0.1", port=8000, reload=True)
