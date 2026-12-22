# syntax=docker/dockerfile:1
# Contexto de construcción: raíz del repositorio.
ARG PYTHON_IMAGE=python:3.13.18-slim-trixie@sha256:608ead88b4be5e5f73e861b3fc7cc07076c9565a907051140a252e4d7be36534
ARG NGINX_IMAGE=nginx:stable-trixie@sha256:3365b0811db5367912f2591c660ec6b4ec3795f3a9e02f675104d1bd25bbb652

FROM ${PYTHON_IMAGE} AS web
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DJANGO_SETTINGS_MODULE=config.settings.prod
WORKDIR /app/backend
COPY backend/requirements.lock ./
# pip solo hace falta aquí. Quitarlo retira también las bibliotecas que trae dentro.
RUN pip install --no-cache-dir --no-deps --only-binary :all: --require-hashes -r requirements.lock \
    && pip uninstall --yes pip
COPY backend/ ./
COPY frontend/ /app/frontend/
# Valores ficticios que existen solo durante esta instrucción; no quedan en la imagen final.
RUN DJANGO_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(64))')" \
    DJANGO_ALLOWED_HOSTS=build DB_NAME=build DB_USER=build DB_PASSWORD=build DB_HOST=build \
    python manage.py collectstatic --noinput
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s --start-period=20s --retries=5 CMD ["python", "healthcheck.py"]
CMD ["gunicorn", "config.wsgi:application"]

FROM ${NGINX_IMAGE} AS proxy
COPY deploy/nginx/nginx.conf /etc/nginx/nginx.conf
COPY deploy/nginx/default.conf /etc/nginx/conf.d/default.conf
COPY --from=web /app/backend/staticfiles /srv/static
# El volumen de certificados locales hereda este propietario al crearse.
USER root
RUN install -d -o 101 -g 101 -m 0700 /etc/nginx/certs
USER 101:101
EXPOSE 8080 8443
HEALTHCHECK --interval=10s --timeout=5s --retries=5 CMD ["curl", "-fsS", "http://127.0.0.1:8081/"]
