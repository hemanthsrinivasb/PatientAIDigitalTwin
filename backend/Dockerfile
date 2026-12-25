# Build from the project root: docker build -f backend/Dockerfile .
FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends libglib2.0-0 && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
COPY requirements.txt ./
COPY backend/requirements.txt backend/
RUN pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r backend/requirements.txt
COPY . .
RUN rm -rf frontend scripts && useradd --create-home app && mkdir -p var && chown -R app:app var
USER app
ENV PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1 HF_HOME=/srv/var/models
WORKDIR /srv/backend
EXPOSE 8000
HEALTHCHECK --interval=30s --start-period=60s CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/health')"
# One worker: rate limits and the job runner live in this process.
CMD ["sh", "-c", "python -m alembic upgrade head && exec python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --no-server-header"]
