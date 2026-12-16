FROM node:26.13.1-bookworm-slim AS ui
WORKDIR /ui
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --include=dev
COPY frontend/ ./
COPY THIRD_PARTY_NOTICES.md /THIRD_PARTY_NOTICES.md
RUN npm run build

FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DJANGO_SETTINGS_MODULE=config.production
WORKDIR /app/backend
COPY backend/requirements-production.txt ./
RUN pip install --no-cache-dir -r requirements-production.txt && pip check
COPY backend/ ./
COPY --from=ui /ui/dist/ /app/frontend/dist/
RUN chown 10001:10001 /app/backend
USER 10001:10001
CMD ["sh", "-c", "python manage.py migrate --noinput && exec gunicorn --config gunicorn.conf.py config.wsgi:application"]
