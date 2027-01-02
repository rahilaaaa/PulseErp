# Build from the repository root: docker build -f backend/Dockerfile .
# Used by the backend, worker and beat services.
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DJANGO_DEBUG=false

WORKDIR /app

COPY backend/requirements.txt backend/requirements.txt
RUN pip install -r backend/requirements.txt

# Editable installs keep the plugins' email templates, which are not declared
# as package data.
COPY packages packages
COPY plugins plugins
RUN pip install -e packages/pulse-plugin-sdk -e plugins/hrms -e plugins/project-management

COPY scripts/deploy scripts/deploy
COPY backend backend
WORKDIR /app/backend

# The key is only for this build step and is not kept in the image.
RUN SECRET_KEY=build-only python manage.py collectstatic --noinput

RUN useradd --system --uid 10001 --no-create-home pulse \
    && install -d -o pulse -g pulse /data/evidence
USER pulse

EXPOSE 8000
CMD ["bash", "/app/scripts/deploy/release.sh", "daphne", "-b", "0.0.0.0", "-p", "8000", "config.asgi:application"]
