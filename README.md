# Sistema de inventario y ventas

Aplicación web para que una pequeña empresa administre usuarios, productos, existencias, ventas, reportes y auditoría.

> **Estado: fase 4e.** Están todas las funciones previstas: acceso, usuarios, roles, catálogo, inventario, ventas, reportes y auditoría. Faltan el endurecimiento, el pipeline, los respaldos y el despliegue. Consulta el [plan](docs/plan.md).

## Tecnologías

Monolito modular con Python 3.13, Django 5.2 LTS, PostgreSQL 18 y Nginx. La interfaz se genera en el servidor. Más detalles en [arquitectura](docs/architecture/arquitectura.md) y [decisiones](docs/architecture/decisiones.md).

## Requisitos previos

- Docker Engine o Docker Desktop, con Compose 2.24.4 o posterior.
- Python 3.13, para generar `.env` y desarrollar fuera de Docker.
- Git.

Probado con Docker 29.10.1 y Compose 5.8.1 en Linux.

## Inicio con Docker Compose

```bash
python deploy/scripts/init_env.py
```

```bash
docker compose build
```

```bash
docker compose up -d --wait
```

Abre <https://localhost:8443>. El navegador mostrará un aviso porque el certificado local es autofirmado.

```bash
python deploy/scripts/smoke.py
```

### Primer administrador

```bash
docker compose exec web python manage.py create_admin tu.usuario --name "Tu nombre"
```

El comando muestra un código de un solo uso. Escríbelo en <https://localhost:8443/restablecer/> para fijar tu contraseña. Sirve también para recuperar el acceso si se pierden todos los administradores.

### Operación

| Acción | Comando |
|---|---|
| Ver registros | `docker compose logs -f` |
| Detener y conservar los datos | `docker compose down` |
| Actualizar | `docker compose build && docker compose up -d --wait` |

`docker compose down -v` **borra la base de datos**.

## Variables de entorno

`init_env.py` crea `.env` con secretos aleatorios y no sobrescribe uno existente. Las variables se describen en [`.env.example`](.env.example). No subas `.env` al repositorio.

Las contraseñas de base de datos se fijan al crear el volumen. Cambiarlas después en `.env` no las cambia en PostgreSQL.

## Desarrollo fuera de Docker

```bash
python -m venv .venv
```

Activa el entorno en Linux o macOS:

```bash
source .venv/bin/activate
```

En Windows PowerShell, usa `.venv\Scripts\Activate.ps1`. Después:

```bash
python -m pip install --upgrade pip
```

```bash
python -m pip install -r Requirements.txt
```

Inicia una base de datos desechable. Sus datos se pierden al detenerla:

```bash
docker compose -f docker-compose.dev.yml up -d --wait
```

```bash
python backend/manage.py migrate
```

```bash
python backend/manage.py runserver
```

## Pruebas y análisis

Requieren la base de datos desechable del paso anterior.

| Comprobación | Comando |
|---|---|
| Pruebas y cobertura | `pytest -n auto --cov` |
| Estilo y errores | `ruff check .` y `ruff format --check .` |
| Análisis de seguridad | `bandit -q -r backend deploy/scripts` |
| Dependencias vulnerables | `pip-audit --disable-pip --require-hashes -r Requirements.txt` |

Consulta los [resultados reales](docs/testing/resultados.md).

## Dependencias

- `Requirements.txt`: ejecución, pruebas y análisis, con versiones y hashes fijos.
- `backend/requirements.lock`: solo ejecución; es lo que instala la imagen.

Ambos se generan. Para cambiarlos, sigue las [convenciones](docs/convenciones.md).

## Producción

Aún no es apto para producción. La configuración prevista:

- Se combina con `docker-compose.prod.yml`, que publica los puertos 80 y 443.
- Requiere `TLS_CERT_DIR`, con `tls.crt` y `tls.key` legibles por el usuario 101.
- Usa el dominio real en `DJANGO_ALLOWED_HOSTS` y `DJANGO_HSTS_SECONDS=31536000` cuando HTTPS esté verificado.

## Datos de demostración

```bash
docker compose exec -e ALLOW_DEMO_DATA=1 web python manage.py seed_demo
```

Crea `demo.admin`, `demo.supervisor`, `demo.inventario` y `demo.cajero` con contraseñas aleatorias, que solo se muestran una vez, y cuatro productos ficticios. No lo uses en producción.

## Retención de la auditoría

Se conservan 12 meses. La purga es irreversible y solo puede hacerla la cuenta propietaria de la base de datos. Primero muestra cuántos eventos eliminaría:

```bash
docker compose run --rm migrate python manage.py purge_audit
```

```bash
docker compose run --rm migrate python manage.py purge_audit --apply
```

No se ejecuta sola: hay que programarla, por ejemplo una vez al mes. Antes, confirma que el plazo cumple la normativa local.

## Respaldo y restauración

Pendientes para la fase 6.

## Estructura

```text
backend/     Aplicación Django, Dockerfile y dependencias
frontend/    Plantillas y archivos estáticos
database/    Cuentas de base de datos, migraciones y datos de prueba
deploy/      Nginx y scripts de operación
docs/        Arquitectura, seguridad, amenazas, diagramas y pruebas
tests/       Pruebas unitarias, de integración y de seguridad
```

`.github/workflows/` se añadirá en la fase 6.

## Limitaciones conocidas

- Una sola instancia, sin alta disponibilidad.
- Consulta también los [riesgos residuales](docs/security/riesgos-residuales.md).

Licencia: [MIT](LICENSE). Vulnerabilidades: [SECURITY.md](SECURITY.md). Uso de IA: [USO_DE_IA.md](USO_DE_IA.md).
