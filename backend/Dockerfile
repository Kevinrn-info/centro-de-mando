# syntax=docker/dockerfile:1
# Imagen mínima, usuario sin privilegios, sin herramientas de compilación en la imagen final.
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN groupadd --gid 10001 app && useradd --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app

WORKDIR /app
# Librerías de Google (login y sincronización): solo si se pide con --build-arg INSTALL_GOOGLE=true.
ARG INSTALL_GOOGLE=false
COPY requirements.txt requirements-google.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
    && if [ "$INSTALL_GOOGLE" = "true" ]; then \
         pip install --no-cache-dir -r requirements-google.txt; \
       fi

COPY app ./app

USER 10001:10001
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD ["python", "-c", "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=2).status==200 else 1)"]

CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-server-header", "--timeout-graceful-shutdown", "5"]
