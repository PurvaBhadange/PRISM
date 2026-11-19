"""
PRISM FastAPI Application Entry Point
Exposes high-performance REST APIs for surveillance monitoring, graph analytics, and case management.
"""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.endpoints import router
from backend.app.data_store import store

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("PRISM.API")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Load datasets, graph topology, and model specifications on application startup."""
    logger.info("Initializing PRISM backend and loading datasets into memory...")
    store.load()
    logger.info("PRISM backend ready for sub-millisecond query execution.")
    yield
    logger.info("Shutting down PRISM backend.")


app = FastAPI(
    title="PRISM Financial Crime Intelligence API",
    description="Predictive Risk Intelligence & Suspicious Transaction Monitoring Subsystem.",
    version="0.1.0",
    lifespan=lifespan,
)

# Enable CORS for frontend integration (default http://localhost:5173, configurable via env)
allowed_origins_env = os.getenv("PRISM_CORS_ORIGINS", "http://localhost:5173")
origins = [origin.strip() for origin in allowed_origins_env.split(",") if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.app.main:app", host="127.0.0.1", port=8000, reload=True)
