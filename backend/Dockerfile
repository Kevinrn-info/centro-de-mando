# syntax=docker/dockerfile:1
# Imagen mínima, usuario sin privilegios, sin herramientas de compilación en la imagen final.
# Fijada por digest (python 3.12.16, consultado 2026-12-03 con `docker buildx imagetools inspect
# python:3.12-slim`). Para actualizar: repetir ese comando, cambiar el digest y reconstruir.
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS base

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

# Estado con escritura (token de Google; ADR 0003). El volumen con nombre hereda este propietario
# la primera vez que se monta. El resto del sistema de archivos es de solo lectura (compose).
RUN mkdir /state && chown 10001:10001 /state && chmod 0700 /state

USER 10001:10001
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD ["python", "-c", "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=2).status==200 else 1)"]

CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-server-header", "--timeout-graceful-shutdown", "5"]
