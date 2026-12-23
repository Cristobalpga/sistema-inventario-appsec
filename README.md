# Sistema de inventario y ventas

Aplicación web para que una pequeña empresa administre usuarios, productos, existencias, ventas, reportes y auditoría.

> **Estado:** todas las fases están implementadas. Falta comprobar el pipeline en GitHub y la revisión humana. Consulta los [criterios de aceptación](docs/aceptacion.md).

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

`init_env.py` crea `.env` con secretos aleatorios. Si ya existe, solo añade las variables que falten. Las variables se describen en [`.env.example`](.env.example). No subas `.env` al repositorio.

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

Crea contraseñas aleatorias para desarrollo e inicia una base de datos desechable. Sus datos se pierden al detenerla:

```bash
python deploy/scripts/init_env.py --dev
```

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

Requieren la base de datos desechable del paso anterior. Las de navegador necesitan `playwright install chromium`; sin él se omiten.

| Comprobación | Comando |
|---|---|
| Pruebas y cobertura | `pytest -n auto --cov` |
| Cobertura de módulos críticos | `python deploy/scripts/coverage_gate.py` |
| Estilo y errores | `ruff check .` y `ruff format --check .` |
| Análisis de seguridad | `bandit -q -c pyproject.toml -r backend deploy/scripts` |
| Dependencias vulnerables | `pip-audit --disable-pip --require-hashes -r Requirements.txt` |

Consulta los [resultados reales](docs/testing/resultados.md).

## Dependencias

- `Requirements.txt`: ejecución, pruebas y análisis, con versiones y hashes fijos.
- `backend/requirements.lock`: solo ejecución; es lo que instala la imagen.

Ambos se generan. Para cambiarlos, sigue las [convenciones](docs/convenciones.md).

## Producción

Antes de usarlo con datos reales, completa lo pendiente en los [criterios de aceptación](docs/aceptacion.md) y lee los [riesgos residuales](docs/security/riesgos-residuales.md). La configuración:

- Se combina con `docker-compose.prod.yml`, que publica los puertos 80 y 443.
- Requiere `TLS_CERT_DIR`, con `tls.crt` y `tls.key` legibles por el usuario 101.
- Usa el dominio real en `DJANGO_ALLOWED_HOSTS` y `DJANGO_HSTS_SECONDS=31536000` cuando HTTPS esté verificado.

## Portal de clientes

Los clientes entran por la misma página que el personal y solo ven sus compras, sus datos y su actividad.

1. Un cliente nuevo pulsa **Crear cuenta de cliente** en el inicio de sesión.
2. El Administrador comprueba su cédula y su usuario, y pulsa **Verificar** en **Clientes**.
3. Desde entonces, quien cobra escribe la cédula al registrar la venta y la compra aparece en la cuenta.

A un cliente que ya existía sin cuenta, el Administrador le da acceso con **Dar acceso** y un código de un solo uso.

## Datos de demostración

```bash
docker compose exec -e ALLOW_DEMO_DATA=1 web python manage.py seed_demo
```

Crea `demo.admin`, `demo.supervisor`, `demo.inventario` y `demo.cajero` con contraseñas aleatorias, que solo se muestran una vez, cuatro productos y cinco clientes ficticios, cada uno con su cuenta y dos compras. No lo uses en producción. Si se repite, solo añade lo que falte.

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

```bash
python deploy/scripts/backup.py create
```

Guarda en `backups/` un archivo cifrado con `BACKUP_PASSPHRASE`, sin sesiones. Prográmalo a diario, copia los archivos a otro lugar y **guarda la clave fuera del servidor**.

Solo se restaura en una base vacía, por ejemplo en un equipo nuevo con su `.env` y las mismas `BACKUP_PASSPHRASE` y `FIELD_ENCRYPTION_KEY`:

```bash
docker compose up -d --wait db
```

```bash
python deploy/scripts/backup.py restore backups/ARCHIVO.dump.gpg
```

```bash
docker compose up -d --wait
```

## Pipeline

[`pipeline.yml`](.github/workflows/pipeline.yml) se ejecuta en cada pull request, en `main`, en las etiquetas `v*`, cada semana y a mano desde **Actions**. Publica las imágenes en GHCR exclusivamente tras un push a `main`, si todos los análisis pasan y un integrante aprueba el entorno `production`. A continuación, solicita a Render el despliegue del digest verificado de la imagen web. La configuración de Render y sus evidencias se describen en [docs/06-nube.md](docs/06-nube.md).

| Etapa | Herramienta |
|---|---|
| Calidad, pruebas y cobertura | Ruff, pytest y coverage |
| SAST | SonarQube, que recibe también la cobertura y el informe de Bandit |
| Secretos en todo el historial | Gitleaks |
| Dependencias | pip-audit |
| Dockerfile e imágenes: configuración, vulnerabilidades, secretos y SBOM | Trivy |
| Despliegue, respaldo y restauración | Docker Compose |
| Análisis dinámico | OWASP ZAP |
| Publicación | Descarga lo publicado y comprueba que es lo analizado |

### Configurar SonarQube en GitHub

En **Settings > Secrets and variables > Actions**:

| Tipo | Nombre | Valor |
|---|---|---|
| Secreto | `SONAR_TOKEN` | Token creado en SonarQube |
| Variable | `SONAR_HOST_URL` | Dirección del servidor. No la crees si usas SonarQube Cloud |
| Variable | `SONAR_ORGANIZATION` | Solo en SonarQube Cloud |
| Variable | `SONAR_PROJECT_KEY` | Solo en SonarQube Cloud, si la clave no es `sistema-inventario-ventas` |

En SonarQube Cloud, desactiva **Automatic Analysis** en **Administration > Analysis Method**: no puede convivir con el pipeline. GitHub no puede llegar a un SonarQube instalado en tu equipo; ese se usa como se explica a continuación.

### SonarQube en tu equipo

```bash
docker compose -f docker-compose.sonar.yml up -d --wait
```

Abre <http://localhost:9000>, entra con `admin` y `admin` y cambia la contraseña. En **My Account > Security**, crea un token de tipo **Global Analysis Token**. En PowerShell:

```powershell
$env:SONAR_TOKEN = "TU_TOKEN"
```

```bash
docker compose -f docker-compose.sonar.yml run --rm scanner
```

El resultado aparece en el panel. Para incluir la cobertura, genera antes los informes con las pruebas:

```bash
coverage xml -o reports/coverage.xml
```

Para detenerlo:

```bash
docker compose -f docker-compose.sonar.yml down
```

## Estructura

```text
backend/     Aplicación Django, Dockerfile y dependencias
frontend/    Plantillas y archivos estáticos
database/    Cuentas de base de datos, migraciones y datos de prueba
deploy/      Nginx y scripts de operación
docs/        Arquitectura, seguridad, amenazas, diagramas y pruebas
tests/       Pruebas unitarias, de integración, de seguridad y de navegador
```

## Limitaciones conocidas

- Una sola instancia, sin alta disponibilidad.
- Consulta también los [riesgos residuales](docs/security/riesgos-residuales.md).

Licencia: [MIT](LICENSE). Vulnerabilidades: [SECURITY.md](SECURITY.md). Uso de IA: [USO_DE_IA.md](USO_DE_IA.md).
