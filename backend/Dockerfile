FROM python:3.11-slim-bookworm

# Set working directory
WORKDIR /app


# ============================================================================
# 配置 apt 和 pip 使用代理（关键！）
# ============================================================================
ARG HTTP_PROXY
ARG HTTPS_PROXY

ENV http_proxy=${HTTP_PROXY} \
    https_proxy=${HTTPS_PROXY} \
    HTTP_PROXY=${HTTP_PROXY} \
    HTTPS_PROXY=${HTTPS_PROXY}


# Install system dependencies
RUN rm -f /etc/apt/sources.list.d/debian.sources && \
printf "deb https://mirrors.aliyun.com/debian bookworm main contrib non-free non-free-firmware\n\
deb https://mirrors.aliyun.com/debian bookworm-updates main contrib non-free non-free-firmware\n\
deb https://mirrors.aliyun.com/debian-security bookworm-security main contrib non-free non-free-firmware\n" \
> /etc/apt/sources.list
RUN apt-get update \
    && apt-get -y --allow-downgrades --allow-change-held-packages install libc6 libc6-dev \
    && apt-get install -y \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

# Copy backend code
COPY . .

# Expose port
EXPOSE 8000

# Start command
CMD ["uvicorn", "application.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
