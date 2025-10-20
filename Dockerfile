FROM python:3.11-slim-bookworm

# 環境變數設定：不產生 .pyc、即時輸出、pip 不快取
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# 安裝系統相依套件 
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       build-essential \
       gcc \
       libpq-dev \
       curl \
       wget \
       dnsutils \
       iputils-ping \
    && rm -rf /var/lib/apt/lists/*

# 安裝 Python 套件
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# 建立 certs 資料夾
RUN mkdir -p /app/keys

COPY keys/ /app/keys/
COPY . .

# 建立非 root 使用者
RUN useradd -m appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8080

CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8080"]
