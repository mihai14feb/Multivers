FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg libchromaprint-tools && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY AGENTS.md ./
COPY packages/contracts packages/contracts
COPY packages/pqcrypto packages/pqcrypto
COPY apps/api apps/api
COPY workers workers
COPY scripts scripts
RUN pip install --no-cache-dir -e packages/contracts -e packages/pqcrypto -e apps/api \
 && for d in workers/audio workers/radar workers/video/render workers/video/clips; do \
      if [ -f "$d/pyproject.toml" ]; then pip install --no-cache-dir -e "$d"; fi; done
ENV PYTHONPATH=/app/workers/audio:/app/workers/radar:/app/workers/video/render:/app/workers/video/clips \
    PYTHONUNBUFFERED=1
