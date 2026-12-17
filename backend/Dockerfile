FROM python:3.12-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

RUN groupadd --system appgroup && useradd --system --gid appgroup --create-home appuser

COPY backend/requirements.txt ./backend/requirements.txt

RUN pip install --no-cache-dir --retries 10 --timeout 120 -r backend/requirements.txt

COPY --chown=appuser:appgroup backend ./backend
COPY --chown=appuser:appgroup machine_learning ./machine_learning

USER appuser

EXPOSE 5000

HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/api/health', timeout=5)"

CMD ["python", "-m", "backend.app"]
