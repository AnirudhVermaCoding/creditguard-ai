FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 CG_DB_PATH=/data/cases.sqlite3
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend /app/backend
COPY benchmark /app/benchmark
COPY evaluation /app/evaluation
RUN useradd --create-home --uid 10001 creditguard && install -d -o creditguard -g creditguard /data
USER creditguard
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]

