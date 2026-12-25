FROM python:3.12-slim AS development
WORKDIR /app
RUN --mount=type=secret,id=ca if [ -f /run/secrets/ca ]; then export PIP_CERT=/run/secrets/ca; fi; pip install --no-cache-dir uv==0.13.9
COPY apps/backend/pyproject.toml apps/backend/uv.lock ./
RUN --mount=type=secret,id=ca if [ -f /run/secrets/ca ]; then export SSL_CERT_FILE=/run/secrets/ca; fi; uv sync --locked --no-dev --no-install-project
COPY apps/backend/src src
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app/src
USER 10001
CMD [".venv/bin/uvicorn","researchrag.main:app","--host","0.0.0.0","--no-access-log","--no-proxy-headers","--reload","--reload-dir","src"]

FROM development AS production
ENV RESEARCHRAG_ENVIRONMENT=production PORT=8000
CMD [".venv/bin/python","-m","researchrag.production"]
