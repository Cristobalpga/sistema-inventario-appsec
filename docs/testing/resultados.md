# Resultados de pruebas

Solo se registran ejecuciones reales. Una prueba sin ejecutar figura como pendiente.

## Fase 4d — 2026-12-22

**Entorno:** el mismo de las fases anteriores.

| Comprobación | Resultado |
|---|---|
| `pytest -n 4 --cov` | 269 aprobadas, 0 fallidas; cobertura de 95 % |
| Ruff, Bandit, pip-audit y Gitleaks | Sin hallazgos nuevos |
| Compose y `smoke.py` | Servicios sanos; 7 de 7 |
| SEC-04 | Se rechazan totales alterados y descuentos por encima del límite; los precios e importes añadidos a la solicitud se ignoran |
| SEC-09 | El cajero recibe 404 en una venta ajena, igual que en una inexistente, y no puede localizarla con los filtros |
| INT-01 | 12 ventas simultáneas sobre 5 unidades: 5 registradas y saldo final 0. Ventas con los mismos productos en orden inverso no se bloquean entre sí |
| INT-02 | La misma venta enviada 8 veces a la vez se registró una vez |
| Actualización de una base de la fase 4c | Correcta, también en los contenedores; las migraciones se revierten y se vuelven a aplicar |
| Recorrido en Chromium contra los contenedores | Venta con descuento, doble clic en «Registrar venta» (una sola venta), anulación por el supervisor y ficha de rol; consola sin errores |

**Fallos encontrados y corregidos:**

| Fallo | Detectado por | Regresión |
|---|---|---|
| Las líneas guardadas no conservaban el orden en que se añadieron | Captura de pantalla | `test_lines_keep_the_order_of_the_form` |

**Limitaciones:** siguen vigentes las de la fase 3.

## Fase 4c — 2026-12-22

**Entorno:** el mismo de las fases anteriores.

| Comprobación | Resultado |
|---|---|
| `pytest -n 4 --cov` | 207 aprobadas, 0 fallidas; cobertura de 94 % |
| Ruff, Bandit, pip-audit y Gitleaks | Sin hallazgos nuevos |
| Compose y `smoke.py` | Servicios sanos; 7 de 7 |
| SEC-08 | Nadie resuelve su propio ajuste, aunque su rol pueda solicitar y aprobar; la base de datos también lo rechaza |
| Concurrencia | 12 salidas simultáneas sobre 5 unidades: 5 aceptadas y saldo final 0. Un formulario enviado 6 veces a la vez generó un movimiento |
| Actualización de una base con un producto previo | Recibe saldo 0; las migraciones se revierten y se vuelven a aplicar |
| Recorrido en Chromium contra los contenedores | Entrada, solicitud de ajuste, aprobación por el supervisor y consulta del cajero correctas; consola sin errores |

**Fallos encontrados y corregidos:**

| Fallo | Detectado por | Regresión |
|---|---|---|
| Solicitar y aprobar un ajuste del mismo producto a la vez podía causar un interbloqueo y un error 500 | Revisión del código; reproducido antes de corregirlo | `test_requesting_while_approving_does_not_deadlock` |
| No se podía solicitar ningún ajuste: dos campos opcionales figuraban como obligatorios | Primera ejecución de las pruebas | `test_adjustment_respects_later_movements` |

**Limitaciones:** siguen vigentes las de la fase 3.

## Fase 4b — 2026-12-22

**Entorno:** el mismo de las fases anteriores.

| Comprobación | Resultado |
|---|---|
| `pytest -n 4 --cov` | 163 aprobadas, 0 fallidas; cobertura de 94 % |
| Ruff, Bandit, pip-audit y Gitleaks | Sin hallazgos nuevos |
| Compose y `smoke.py` | Servicios sanos; 7 de 7 |
| SEC-06 en Chromium | Un producto con `<script>` y `onerror` en nombre y descripción se mostró como texto en cuatro páginas; no se ejecutó nada |
| Recorrido por rol en Chromium | Inventario crea, cambia el precio y desactiva; el cajero recibe 404 en el producto inactivo y 403 al intentar crear |

**Fallos encontrados y corregidos:**

| Fallo | Detectado por | Regresión |
|---|---|---|
| Una variable que empezara por `$` no se leía bien y podía mostrarse en un error | Al definir el símbolo de moneda | `test_secrets_are_read_literally_and_never_shown` |
| Un producto movido a la vez a una categoría inactiva podía activarse en ella | Revisión del código | `test_stale_product_cannot_open_in_a_closed_category` |
| Las categorías no salían en orden alfabético | Captura de pantalla | `test_categories_are_listed_alphabetically` |

**Limitaciones:** siguen vigentes las de la fase 3.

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
| SEC-06 | Aprobada en la fase 4b, para usuarios y catálogo. En la 4c se añadió la prueba de escape del inventario, sin repetirla en navegador |
| SEC-08 | Aprobada en la fase 4c |
| SEC-04, SEC-09, INT-01 e INT-02 | Aprobadas en la fase 4d |
| SEC-05, 10 y 12 | Pendientes. Los filtros del catálogo ya tienen pruebas de inyección |
| OPS-01, OPS-02 | Pendientes |

SEC-03, 07, 11 y 14 se ampliarán con cada módulo nuevo.
