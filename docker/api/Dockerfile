# DataBuddy-BI API · Python 3.11 slim
# Sprint 1 Task 1.6

FROM python:3.11-slim

# System deps (gcc for asyncpg/aiomysql build wheels; curl for healthcheck)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python deps first (cache layer)
COPY backend/pyproject.toml backend/.env.example ./
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir \
        fastapi 'uvicorn[standard]' pydantic pydantic-settings \
        sqlalchemy asyncpg alembic aiomysql \
        openpyxl sqlglot anthropic openai \
        reportlab matplotlib python-multipart \
        pytest pytest-asyncio httpx ruff black pyyaml

# Copy source
COPY backend/ ./

# Apply migrations and launch
ENV PYTHONUNBUFFERED=1
EXPOSE 8000

# Default command (overridden by docker-compose)
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
