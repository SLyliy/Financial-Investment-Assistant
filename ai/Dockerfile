FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
      build-essential \
      gcc \
      libpq-dev \
      wget \
    && rm -rf /var/lib/apt/lists/*

COPY ai/requirements.txt .

RUN pip install --upgrade pip setuptools wheel && \
    pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["bash", "ai/forecasting/src/wait-for-db-init-ai.sh"]