# Resultados de pruebas

Solo se registran ejecuciones reales. Una prueba sin ejecutar figura como pendiente.

## Fase 4a — 2026-12-22

**Entorno:** el mismo de la fase 3. Las pruebas usan PostgreSQL real con la cuenta limitada `inventario_app`.

| Comprobación | Resultado |
|---|---|
| `pytest -n 4 --cov` | 114 aprobadas, 0 fallidas; cobertura de 93 % |
| Ruff, Bandit y pip-audit | Sin hallazgos |
| Gitleaks sobre el historial | Un falso positivo, la contraseña ficticia de `tests/conftest.py`, marcado como excepción en su línea; sin otros hallazgos |
| Compose y `smoke.py` | Servicios sanos; 7 de 7 |
| Recorrido en Chromium contra los contenedores | Correcto, sin errores de consola ni avisos de CSP |
| Límite de Nginx en `/entrar/` | De 25 envíos, 18 recibieron 429; la consulta GET siguió disponible |
| Contraseñas y códigos usados en el recorrido | No aparecen en los registros de los contenedores |

El recorrido incluyó crear el primer administrador, crear un cajero, fijar ambas contraseñas, comprobar el rechazo del cajero en `/usuarios/`, desactivarlo con su sesión abierta y cerrar sesión. Se hizo con un script temporal; la prueba de navegador permanente se añadirá en la fase 5.

**Fallos encontrados y corregidos:**

| Fallo | Detectado por | Regresión |
|---|---|---|
| Quitar un bloqueo fallaba: faltaba un permiso de base de datos | Pruebas con la cuenta limitada | `test_unlock_removes_lockout` |
| La ficha de un rol mostraba sus permisos sin marcar | Captura de pantalla | `test_role_form_shows_current_permissions` |
| Los avisos 4xx y 5xx de Django perdían el ID de correlación | Lectura de registros | `test_error_logs_keep_the_request_id` |

**Limitaciones:** las de la fase 3 sobre la construcción de imágenes y los sistemas operativos siguen vigentes.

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
| SEC-01, 02, 03, 07, 11, 13 y 14 | Aprobadas en la fase 4a, para los módulos existentes |
| SEC-04 a 06, 08 a 10 y 12 | Pendientes |
| INT-01, INT-02, OPS-01, OPS-02 | Pendientes |

SEC-03, 07, 11 y 14 se ampliarán con cada módulo nuevo.
