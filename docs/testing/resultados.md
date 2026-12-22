# Resultados de pruebas

Solo se registran ejecuciones reales. Una prueba sin ejecutar figura como pendiente.

## Pipeline en GitHub — 2026-12-22

Versión `7747c37` de `main`.

| Comprobación | Resultado |
|---|---|
| SonarQube Cloud | 0 errores, 0 vulnerabilidades y 0 puntos de seguridad pendientes; cobertura de 97,0 %; umbral de calidad superado |
| Imágenes `web` y `proxy` en GHCR | Publicadas con la etiqueta de esa versión. La publicación exige que pasen las pruebas, SonarQube, Gitleaks, pip-audit, Trivy y ZAP |

El primer análisis en SonarQube Cloud encontró 8 vulnerabilidades y el siguiente, una más. Todas están corregidas; el [análisis de vulnerabilidades](../02-analisis-de-vulnerabilidades.md) las describe.

## SonarQube y análisis de las imágenes en local — 2026-12-22

Se ejecutaron en local las herramientas y los comandos de `pipeline.yml`, antes de subirlos a GitHub.

| Comprobación | Resultado |
|---|---|
| `pytest --cov` | 400 aprobadas, 0 fallidas; cobertura de 97 % |
| SonarQube Community 26.12 | 0 errores, 0 vulnerabilidades y 0 puntos de seguridad en 6881 líneas; cobertura de 97,0 %. Queda un aviso de accesibilidad |
| `sonar_gate.py` | Rechazó el primer análisis, con 6 vulnerabilidades, y aprobó el segundo |
| Trivy, imágenes | Primer análisis: vulnerabilidades altas y críticas con corrección en `web` y `proxy`. Tras corregirlas, 0 en ambas. Sin secretos |
| Trivy, `Dockerfile` | 0 hallazgos altos o críticos |
| Gitleaks 8.30.0, en todo el historial | Sin hallazgos |
| pip-audit | Sin vulnerabilidades conocidas |
| OWASP ZAP | 58 comprobaciones superadas, ninguna alerta alta ni media. Una baja: falta HSTS, que en local está desactivado a propósito |
| Despliegue, `smoke.py` y restauración de un respaldo | 7 de 7; coinciden ventas, importe, auditoría y tarjetas |
| Publicación en un registro local | Lo publicado coincide con lo analizado; una imagen alterada se rechaza |

**SonarQube** señaló seis vulnerabilidades, todas falsos positivos: tres textos con la palabra «password» en el catálogo de auditoría, la memoria compartida propia del contenedor y dos por el certificado autofirmado que consulta `smoke.py`. Están excluidas una por una, con su motivo, en `sonar-project.properties`.

**Trivy** sí encontró problemas reales: Nginx 1.30.6 y paquetes de su imagen base sin actualizar, y bibliotecas que `pip` lleva dentro. Se cambió a la imagen oficial de Nginx (1.30.9), que se actualiza más a menudo, y se retiró `pip` de la imagen final.

## Tarjetas y sesión única — 2026-12-22

| Comprobación | Resultado |
|---|---|
| `pytest --cov` | 399 aprobadas, 0 fallidas; cobertura de 97 % |
| SEC-19 | Un acceso nuevo cierra la sesión anterior; con cuatro accesos a la vez queda una sola |
| SEC-20 | Un cliente no puede ver, cambiar ni borrar tarjetas ajenas; un número inválido se rechaza sin repetirlo en la página |
| Bandit 1.9 y Gitleaks 8.30.0 | Sin hallazgos en el código ni en el historial. Bandit detecta el fallo de prueba |
| Actualización desde la versión anterior | Migración aplicada sobre una base con datos; se conservaron |

## Registro de clientes y transferencias — 2026-12-22

| Comprobación | Resultado |
|---|---|
| `pytest --cov` | 380 aprobadas, 0 fallidas; cobertura de 97 % |
| SEC-17 | El registro solo crea clientes sin verificar; usar la cédula de otra persona no da acceso a sus compras ni revela que existe |
| SEC-18 | Se ignora un número de transferencia enviado por el navegador; la base no permite cambiarlo |
| Actualización desde la versión anterior | Migraciones aplicadas sobre una base con datos; se conservaron |
| Despliegue con Docker Compose | Imágenes construidas y pila en marcha con Nginx; un alta correcta y corte con 429 al insistir |

## Portal de clientes — 2026-12-22

| Comprobación | Resultado |
|---|---|
| `pytest --cov` | 365 aprobadas, 0 fallidas; cobertura de 97 % |
| SEC-16 | Un cliente no puede ver compras ni datos ajenos, usar rutas del personal, cambiar de rol ni recibir otros permisos |
| Actualización desde la versión anterior | Migraciones y datos de demostración aplicados sobre una base con datos; se conservaron |
| `coverage_gate.py` y Ruff | Sin hallazgos |

## Clientes, transferencias e interfaz — 2026-12-22

| Comprobación | Resultado |
|---|---|
| `pytest -n 4 --cov` | 356 aprobadas, 0 fallidas; cobertura de 97 % |
| SEC-15 | Las tarjetas, los datos de clientes y el número de transferencia están cifrados en la base; un valor copiado a otra columna no se descifra |
| `coverage_gate.py` y Ruff | Sin hallazgos |
| Capturas en Chromium, en escritorio y móvil | Sin errores de consola ni de CSP |

## Fases 5 a 7 — 2026-12-22

**Entorno:** el mismo de las fases anteriores, con Chromium 159 y Playwright 1.63.0.

| Comprobación | Resultado |
|---|---|
| `pytest -n 4 --cov` | 355 aprobadas, 0 fallidas; cobertura de 97 % |
| `coverage_gate.py` | 100 % de ramas en ventas, inventario y permisos |
| Ruff, Bandit, pip-audit y Gitleaks | Sin hallazgos |
| Compose y `smoke.py` | Servicios sanos; 7 de 7 |
| Pruebas de navegador | 11: flujo por rol, descarga, XSS almacenado, CSP, volver atrás tras salir y uso en pantalla de móvil |
| Caja durante 20 reportes anuales, con 365 000 ventas | Antes, hasta 18 s; después, hasta 0,1 s. Nginx rechazó 17 reportes con 429 |
| OPS-01 | Respaldo de 365 001 ventas en 7 s y restauración en otra base en 14 s: coinciden ventas, importe total, movimientos y eventos; ninguna sesión copiada. Se rechazan una clave errónea y una base con datos. La aplicación restaurada pasa `smoke.py` |
| OPS-02 | El contenedor `web` usa el usuario 10001, sin capacidades y con disco de solo lectura. La cuenta de la aplicación no puede alterar la auditoría, borrar ventas ni crear tablas. **Falta el análisis de imágenes** |

Los hallazgos corregidos están en la [revisión OWASP](../security/owasp-top10-2025.md).

**Sin ejecutar:** el pipeline en GitHub y, con él, Trivy y ZAP. Se ejecutaron después en local; consulta «SonarQube y análisis de las imágenes».

## Fase 4e — 2026-12-22

**Entorno:** el mismo de las fases anteriores.

| Comprobación | Resultado |
|---|---|
| `pytest -n 4 --cov` | 331 aprobadas, 0 fallidas; cobertura de 96 % |
| Ruff, Bandit, pip-audit y Gitleaks | Sin hallazgos nuevos |
| Compose y `smoke.py` | Servicios sanos; 7 de 7 |
| SEC-05 | Nueve cargas de inyección en cada filtro de las 11 pantallas con filtros: ninguna altera la consulta ni causa un error 500 |
| SEC-10 | Cada rol contra cada exportación, según la matriz. Las fórmulas en nombres se neutralizan en el CSV |
| SEC-12 | Se rechazan periodos de más de 366 días y exportaciones demasiado grandes; una consulta lenta se cancela. De 60 reportes simultáneos, Nginx rechazó 45 con 429 y las ventas siguieron disponibles |
| Exactitud | Los reportes coinciden con importes calculados a mano, también en los límites del periodo y con otra zona horaria |
| Purga con la cuenta de la aplicación | Denegada por PostgreSQL |
| Purga con la cuenta propietaria | Eliminó solo el evento caducado y dejó constancia |
| Recorrido en Chromium contra los contenedores | Correcto con los cuatro roles, incluida una descarga |

**Rendimiento**, con 10 000 productos y 365 000 ventas de tres líneas en un año, sin pasar por Nginx:

| Reporte | 30 días | 366 días |
|---|---|---|
| Ventas por periodo | 0,1 s | 0,1 s |
| Más vendidos | 0,7 s | 2,8 s |
| Inventario | 0,3 s | 1,3 s |
| Movimientos | menos de 0,1 s | 0,1 s |
| Auditoría | menos de 0,1 s | menos de 0,1 s |

Con ese volumen, 30 días de movimientos superan las 50 000 filas: hay que exportarlos por periodos más cortos.

**Fallos encontrados y corregidos:**

| Fallo | Detectado por | Regresión |
|---|---|---|
| «Más vendidos» lanzaba dos veces la consulta más costosa (4 s) | Medición con un año de datos | Sin prueba automática; medido de nuevo en 2,8 s |
| `.gitignore` excluía el módulo `apps/reports` y sus plantillas: el repositorio publicado no habría arrancado, y Ruff no los revisaba | Pruebas desde un clon limpio | Las pruebas desde un clon limpio; el pipeline de la fase 6 las hará siempre |
| Los detalles de auditoría mostraban el valor nuevo antes que el anterior | Prueba | `test_audit_view` |
| La tabla de auditoría partía los nombres a media palabra | Captura de pantalla | Sin prueba automática |

**Limitaciones:** siguen vigentes las de la fase 3.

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
- No se probó en macOS. La persona responsable instaló y usó en Windows, con Docker, las versiones anteriores a este cambio; no se ejecutaron allí las pruebas automáticas.
- `check --deploy` avisa de que HSTS no incluye subdominios ni precarga. Es intencional: depende del dominio de producción.

## Estado de las pruebas de amenazas

| Pruebas | Estado |
|---|---|
| SEC-01, 02, 03, 07, 11, 13 y 14 | Aprobadas en la fase 4a, para los módulos existentes |
| SEC-06 | Aprobada en la fase 4b, para usuarios y catálogo. Ampliada en la 5 a todos los módulos, en navegador |
| SEC-08 | Aprobada en la fase 4c |
| SEC-04, SEC-09, INT-01 e INT-02 | Aprobadas en la fase 4d |
| SEC-05, 10 y 12 | Aprobadas en la fase 4e |
| SEC-15 | Aprobada al añadir clientes |
| OPS-01 | Aprobada en la fase 6 |
| OPS-02 | Parcial en esa fecha; el análisis de imágenes se completó después |
