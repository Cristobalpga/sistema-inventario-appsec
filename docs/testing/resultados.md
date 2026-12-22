# Resultados de pruebas

Solo se registran ejecuciones reales. Una prueba sin ejecutar figura como pendiente.

## Fase 3 — 2026-12-22

**Entorno:** Linux, Docker 29.10.1, Compose 5.8.1, Python 3.13.18. Se partió de un clon limpio del repositorio.

| Comprobación | Resultado |
|---|---|
| Instalación limpia de `Requirements.txt` con hashes | Correcta |
| `pytest --cov` | 32 aprobadas, 0 fallidas; cobertura de 83 % |
| `ruff check` y `ruff format --check` | Sin hallazgos |
| `bandit` | Sin hallazgos; excepciones justificadas en `gunicorn.conf.py`, `healthcheck.py`, `dev.py`, `lock.py` y `smoke.py` |
| `pip-audit` | Sin vulnerabilidades conocidas |
| Gitleaks 8.30.1 sobre el historial | Sin secretos |
| `docker compose up` y `smoke.py` | Servicios sanos; 7 de 7 comprobaciones correctas |
| Lo mismo con `docker-compose.prod.yml` y un certificado de prueba | 7 de 7 correctas; HTTP redirige a HTTPS y HSTS está activo |

La cobertura no contabiliza `prod.py`, porque sus pruebas lo cargan en procesos aparte. El umbral de 85 % se exigirá en la fase 5.

**Verificaciones manuales sobre los contenedores:**

| Control | Resultado |
|---|---|
| Procesos sin root | `web` 10001, `proxy` 101, `db` como `postgres` |
| Privilegios de `inventario_app` | Denegados `DELETE`, `CREATE TABLE` y `CREATE TEMP TABLE` |
| Red | `web` no sale a Internet; `proxy` no resuelve `db` |
| Límite de tasa | De 120 solicitudes casi simultáneas, 76 recibieron 429 |
| Cuerpo mayor de 1 MB | 413 |
| Persistencia tras `down` y `up` | Datos conservados |
| Migración `core.0001` | Se aplica y se revierte |

**Limitaciones:**

- Para construir las imágenes en el entorno de desarrollo remoto se usó una imagen base de Python con el certificado de su proxy de red añadido. La construcción sin ese cambio no se ha probado.
- No se probó en Windows ni macOS.
- `check --deploy` avisa de que HSTS no incluye subdominios ni precarga. Es intencional: depende del dominio de producción.
- El escaneo de imágenes con Trivy, Semgrep y ZAP está pendiente (fase 6).

## Estado de las pruebas de amenazas

| Pruebas | Estado |
|---|---|
| SEC-03 y SEC-11 | Parciales: POST sin token y errores sin detalles internos |
| SEC-01, 02, 04 a 10, 12 a 14 | Pendientes |
| INT-01, INT-02, OPS-01, OPS-02 | Pendientes |
