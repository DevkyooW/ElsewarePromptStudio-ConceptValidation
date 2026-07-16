# Elseware Prompt Studio - Backend Dockerfile
# Multi-stage build for minimal attack surface

# ==================== Stage 1: Build ====================
ARG PYTHON_IMAGE=python:3.12-slim
FROM ${PYTHON_IMAGE} AS builder

WORKDIR /build

# Use a mainland PyPI mirror during container builds; callers can override it.
ARG PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple/

# Install build dependencies
RUN sed -i 's|deb.debian.org/debian|mirrors.aliyun.com/debian|g' /etc/apt/sources.list.d/debian.sources && \
    apt-get update && \
    apt-get install -y --no-install-recommends gcc libpq-dev && \
    rm -rf /var/lib/apt/lists/*

# Copy and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir --timeout 180 --retries 8 \
    --index-url "${PIP_INDEX_URL}" --prefix=/install -r requirements.txt

# ==================== Stage 2: Runtime ====================
FROM ${PYTHON_IMAGE}

# Security: install only runtime dependencies
RUN sed -i 's|deb.debian.org/debian|mirrors.aliyun.com/debian|g' /etc/apt/sources.list.d/debian.sources && \
    apt-get update && \
    apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    antiword \
    && rm -rf /var/lib/apt/lists/*

# Security: create non-root user
RUN groupadd -r elseware && useradd -r -g elseware -d /app -s /sbin/nologin elseware

WORKDIR /app

# Copy installed Python packages from builder
COPY --from=builder /install /usr/local

# Copy application code from repository root build context
COPY backend ./backend
COPY config ./config
COPY skills ./skills

# Create data directories
RUN mkdir -p /app/data/assets && \
    chown -R elseware:elseware /app

# Switch to non-root user
USER elseware

# Expose port (nginx handles external traffic)
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --retries=3 --start-period=10s \
    CMD curl -f http://localhost:8000/health || exit 1

# Run with uvicorn (production settings)
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4", "--log-level", "info"]
