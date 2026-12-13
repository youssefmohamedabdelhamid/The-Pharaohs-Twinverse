# syntax=docker/dockerfile:1.7
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
COPY backend/requirements.txt /app/requirements.txt
COPY shared /app/shared
# Optional extra CA (only for build machines behind a TLS-inspecting proxy): docker compose
# passes it as a BuildKit secret; it is never stored in an image layer.
RUN --mount=type=secret,id=extra_ca,required=false \
    if [ -s /run/secrets/extra_ca ]; then export PIP_CERT=/run/secrets/extra_ca; fi; \
    pip install -r /app/requirements.txt /app/shared && pip freeze > /app/requirements.lock
COPY backend/statuetwin /app/statuetwin
RUN useradd --uid 10001 --create-home app && mkdir -p /keys /exhibit_transfer && chown app /keys /exhibit_transfer
USER app
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s --start-period=20s --retries=6 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/health',timeout=4).status==200 else 1)"
CMD ["uvicorn", "statuetwin.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2", "--timeout-graceful-shutdown", "5"]
