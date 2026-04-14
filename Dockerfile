# Stage 1: Build Next.js frontend static export
FROM node:20-slim AS frontend-builder
WORKDIR /app/frontend

# Copy package files first for layer caching
COPY frontend/package*.json ./
RUN npm ci

# Copy full frontend source and build
COPY frontend/ ./
RUN npm run build

# Stage 2: Python runtime — backend + static files
FROM python:3.12-slim AS runtime
WORKDIR /app

# Install curl for healthcheck, then install uv
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir uv

# Copy dependency files first for layer caching
COPY backend/pyproject.toml backend/uv.lock ./

# Install Python dependencies into a virtualenv
RUN uv sync --frozen --no-dev

# Add the virtualenv to PATH so uvicorn is available directly
ENV PATH="/app/.venv/bin:$PATH"

# Copy backend application code
COPY backend/app/ ./app/

# Copy frontend static build output (served by FastAPI)
COPY --from=frontend-builder /app/frontend/out/ ./static/

# Ensure db directory exists (volume mount target)
RUN mkdir -p /app/db

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8000/api/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
