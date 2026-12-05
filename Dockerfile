# PRISM High-Throughput Surveillance & Financial Crime Detection Platform
# Production Backend Container Specification

FROM python:3.11-slim as base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PORT=8000

WORKDIR /app

# Install system dependencies required for compiling extensions
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    sqlite3 \
    && rm -rf /var/lib/apt/lists/*

# Install Python requirements
COPY requirements-runtime.txt .
RUN pip install --no-cache-dir -r requirements-runtime.txt

# Copy application source
COPY backend/ ./backend/
COPY ml/ ./ml/
COPY scripts/ ./scripts/

# Create runtime directories for data, models, and SQLite databases
RUN mkdir -p /app/data/models /app/data/processed && \
    chmod 700 /app/data && \
    chmod +x /app/scripts/docker_entrypoint.sh

# Non-root unprivileged container user
RUN useradd -u 1000 -m -s /bin/bash prismuser && \
    chown -R prismuser:prismuser /app
USER prismuser

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=60s --retries=3 \
    CMD sh -c 'curl -f http://localhost:${PORT:-8000}/health || exit 1'

CMD ["/app/scripts/docker_entrypoint.sh"]
