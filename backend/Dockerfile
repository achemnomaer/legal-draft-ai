FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

COPY backend /app/backend
COPY samples /app/samples

RUN mkdir -p /app/.data/chroma /app/.data/uploads

ENV CHROMA_PATH=/app/.data/chroma \
    SQLITE_PATH=/app/.data/legaldraft.db \
    UPLOAD_DIR=/app/.data/uploads \
    FRONTEND_ORIGIN=http://localhost:3000

EXPOSE 8000

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
