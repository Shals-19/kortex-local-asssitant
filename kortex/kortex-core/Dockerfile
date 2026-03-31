# =============================================================================
# KORTEX Core - Multi-stage Dockerfile
# Python 3.11+ with uv package management
# =============================================================================

# -----------------------------------------------------------------------------
# Stage 1: Builder - Install dependencies
# -----------------------------------------------------------------------------
FROM python:3.11-slim as builder

WORKDIR /app

# Install system dependencies for building
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    git \
    && rm -rf /var/lib/apt/lists/*

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

# Copy dependency files
COPY pyproject.toml ./

# Install dependencies (system-wide for production)
RUN uv pip install --system -r pyproject.toml

# -----------------------------------------------------------------------------
# Stage 2: Development - Full environment with dev dependencies
# -----------------------------------------------------------------------------
FROM python:3.11-slim as development

WORKDIR /app

# Install runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    git \
    && rm -rf /var/lib/apt/lists/*

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

# Copy dependency files
COPY pyproject.toml ./

# Install all dependencies including dev
RUN uv pip install --system -r pyproject.toml
RUN uv pip install --system -e ".[dev]"

# Copy application code
COPY . .

# Create non-root user
RUN useradd --create-home --shell /bin/bash kortex
RUN chown -R kortex:kortex /app
USER kortex

EXPOSE 8420

# Development server with hot reload
CMD ["uvicorn", "kortex.main:app", "--host", "0.0.0.0", "--port", "8420", "--reload"]

# -----------------------------------------------------------------------------
# Stage 3: Production - Optimized minimal image with aggressive layer caching
# -----------------------------------------------------------------------------
FROM python:3.11-slim as production

WORKDIR /app

# Install minimal runtime dependencies (cached layer)
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean

# Copy installed packages from builder (large cached layer)
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy application code (separate layer for frequent changes)
COPY kortex ./kortex

# Create non-root user and set permissions (cached layer)
RUN useradd --create-home --shell /bin/bash kortex && \
    mkdir -p /app/data && \
    chown -R kortex:kortex /app
USER kortex

EXPOSE 8420

# Production server with optimized workers
CMD ["uvicorn", "kortex.main:app", "--host", "0.0.0.0", "--port", "8420", "--workers", "4", "--loop", "uvloop", "--http", "httptools"]
