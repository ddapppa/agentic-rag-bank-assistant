# Image untuk menjalankan aplikasi chat.
# Dokumen dan indeksnya tidak ikut disimpan, karena hak ciptanya milik penerbit. Folder data dipasang dari luar.
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 HF_HOME=/models
WORKDIR /project

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Model pencarian disimpan di image, jadi aplikasi bisa menyala tanpa mengunduhnya lagi.
COPY src/__init__.py src/config.py src/
RUN python -c "from sentence_transformers import SentenceTransformer; from src import config; \
SentenceTransformer(config.EMBEDDING_MODEL, revision=config.EMBEDDING_REVISION, device='cpu')"
ENV HF_HUB_OFFLINE=1

COPY . .
RUN useradd --uid 1000 app && chown -R app data
USER app

EXPOSE 8000
HEALTHCHECK --interval=30s --start-period=60s CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"]
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
