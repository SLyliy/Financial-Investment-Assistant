# CMD ["python", "data/scheduler.py"]
FROM python:3.11-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app

WORKDIR /app

# Install PostgreSQL client and build tools
RUN apt-get update && apt-get install -y --no-install-recommends \
    bash \
    ca-certificates \
    curl \
    postgresql-client \
    build-essential \
    gcc \
    g++ \
    python3-dev \
    dos2unix \
  && rm -rf /var/lib/apt/lists/*

# Install Python dependencies that don't need compilation first
RUN pip install --upgrade pip \
  && pip install --no-cache-dir websocket-client requests

# --- Install backend requirements
COPY backend/requirements.txt backend-requirements.txt
RUN pip install --no-cache-dir -r backend-requirements.txt

# --- Install AI requirements
COPY ai/requirements.txt ai-requirements.txt
RUN pip install --no-cache-dir -r ai-requirements.txt

# Playwright
RUN playwright install chromium

COPY . .

RUN dos2unix /app/data/wait-for-db-init.sh && chmod +x /app/data/wait-for-db-init.sh

CMD ["bash", "/app/data/wait-for-db-init.sh"]
