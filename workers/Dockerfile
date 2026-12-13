# syntax=docker/dockerfile:1.7
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
COPY workers/requirements.txt /app/requirements.txt
COPY shared /app/shared
RUN --mount=type=secret,id=extra_ca,required=false \
    if [ -s /run/secrets/extra_ca ]; then export PIP_CERT=/run/secrets/extra_ca; fi; \
    pip install -r /app/requirements.txt /app/shared && pip freeze > /app/requirements.lock
COPY workers/statuetwin_workers /app/statuetwin_workers
RUN useradd --uid 10001 --create-home app
USER app
# Liveness: the consume loop touches /tmp/worker_alive at least every few seconds.
# Job-level health is the per-job heartbeat checked by the Job Reaper in the core.
HEALTHCHECK --interval=15s --timeout=3s --start-period=20s --retries=3 \
  CMD python -c "import os,time,sys; sys.exit(0 if time.time()-os.path.getmtime('/tmp/worker_alive')<30 else 1)"
CMD ["python", "-m", "statuetwin_workers"]
