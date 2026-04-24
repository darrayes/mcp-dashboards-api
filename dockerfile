FROM python:3.11-slim

# Prevents .pyc files, ensures stdout/stderr are unbuffered
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install uv
RUN pip install --no-cache-dir uv

# Copy dependency files first (layer caching)
COPY pyproject.toml uv.lock ./

# Install only production deps (no dev group)
RUN uv sync --frozen --no-dev

# Copy application source
COPY server/ ./server/
COPY static/ ./static/

# Non-root user for security
RUN adduser --disabled-password --gecos "" appuser && \
    chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

CMD ["uv", "run", "custom-mcp-server", "--port", "8000"]