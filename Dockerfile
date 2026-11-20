# Backend image for ShopBD AI Support (FastAPI + SQLite on a persistent disk)
# datetime.UTC is used in the code, so Python 3.11+ is required.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py ./
COPY app ./app
COPY knowledge ./knowledge
COPY scripts ./scripts

EXPOSE 8000

# ONE worker only: SQLite + in-memory rate limiter.
# --proxy-headers lets rate limiting and audit logs see the real client IP behind Render's proxy.
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
