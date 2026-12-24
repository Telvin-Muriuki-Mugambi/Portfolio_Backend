FROM python:3.13-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY Pipfile Pipfile.lock ./
RUN pip install --no-cache-dir pipenv \
    && pipenv sync --system

COPY app ./app
COPY migrations ./migrations
COPY run.py ./

EXPOSE 8000

# Rate limits are held in memory, so keep a single worker process.
# Hosts such as Railway inject PORT; fall back to 8000 for Docker Compose.
CMD ["sh", "-c", "exec gunicorn --workers 1 --bind 0.0.0.0:${PORT:-8000} 'app:create_app()'"]
