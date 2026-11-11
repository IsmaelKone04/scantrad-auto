# ============================================================
# Scantrad Auto — Dockerfile multi-stage
#
# 3 étapes, 2 images finales :
#   - `api`    : FastAPI + frontend compilé  (~250 Mo, sans IA)
#   - `worker` : pipeline IA                 (lourde : PyTorch, Paddle…)
#
#   docker build --target api    -t scantrad-app .
#   docker build --target worker -t scantrad-worker .
# ============================================================

# ------------------------------------------------------------
# Étape 1 : compilation du frontend React (jetée ensuite)
# ------------------------------------------------------------
FROM node:20-alpine AS webbuild
WORKDIR /build
# D'abord les manifestes seuls : le cache Docker évite de réinstaller
# node_modules à chaque changement de code source.
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

# ------------------------------------------------------------
# Base Python commune
# ------------------------------------------------------------
FROM python:3.11-slim AS pybase
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1
WORKDIR /app/server

# ------------------------------------------------------------
# Image finale : API (légère, sans aucune dépendance IA)
# ------------------------------------------------------------
FROM pybase AS api
COPY server/requirements.txt ./
RUN pip install -r requirements.txt
COPY server/ ./
# Frontend compilé, servi par FastAPI (voir app/main.py)
COPY --from=webbuild /build/dist ./webdist
# Utilisateur non-root (DevSecOps : jamais de conteneur root en production)
RUN useradd --create-home scantrad && mkdir -p /data && chown -R scantrad /data /app
USER scantrad
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health', timeout=4)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

# ------------------------------------------------------------
# Image finale : worker IA
# ------------------------------------------------------------
FROM pybase AS worker
# Bibliothèques système requises par OpenCV headless et Paddle
RUN apt-get update && apt-get install -y --no-install-recommends \
        libgl1 libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/*
COPY server/requirements.txt server/requirements-worker.txt ./
# PyTorch CPU depuis l'index officiel CPU : évite d'embarquer CUDA (~2 Go).
# torch ET torchvision sont installés ENSEMBLE depuis cet index pour que pip
# résolve une paire ABI-compatible (sinon, torchvision récupéré plus tard
# depuis PyPI standard comme dépendance d'ultralytics peut retomber sur une
# version décalée d'une release par rapport à torch -> RuntimeError
# "operator torchvision::nms does not exist" au premier appel YOLO).
RUN pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu \
    && pip install -r requirements.txt -r requirements-worker.txt \
    # --no-deps : voir la note dans requirements-worker.txt (conflit de
    # métadonnées non fonctionnel avec pillow>=10, ses vraies dépendances
    # sont déjà installées via ultralytics/paddleocr).
    && pip install --no-deps "simple-lama-inpainting==0.1.2"
COPY server/ ./
RUN useradd --create-home scantrad && mkdir -p /data && chown -R scantrad /data /app
USER scantrad
# Cache des modèles IA sur le volume partagé (téléchargés une seule fois)
ENV HF_HOME=/data/models
CMD ["python", "-m", "worker.runner"]
