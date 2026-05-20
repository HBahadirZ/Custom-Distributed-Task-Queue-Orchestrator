FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src
COPY scripts ./scripts
COPY data ./data

RUN pip install --no-cache-dir \
    "fastapi>=0.115.0" \
    "uvicorn[standard]>=0.32.0" \
    "redis>=5.2.0" \
    "pydantic-settings>=2.6.0" \
    "pillow>=11.0.0" \
    "reportlab>=4.2.0" \
    "pandas>=2.2.0" \
    "httpx>=0.28.0"

ENV PYTHONPATH=/app/src
ENV PYTHONUNBUFFERED=1
