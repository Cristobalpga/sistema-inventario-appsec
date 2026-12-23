# 02. Análisis de vulnerabilidades

| | |
|---|---|
| Fecha | 2026-12-22 |
| Versión analizada | [`7747c37`](https://github.com/Cristobalpga/sistema-inventario-appsec/commit/7747c37daab275cdd00980bcb21f7acdc3fa4b92) |
| Resultado | 10 vulnerabilidades encontradas y corregidas; ninguna crítica ni alta conocida sin resolver |

Documentos relacionados: [modelo de amenazas](01-modelo-de-amenazas.md) y [controles](03-controles.md).

> **Alcance del resultado.** La revisión la hizo la misma herramienta de IA que escribió el código. No equivale a una auditoría independiente ni a una prueba de penetración, y no demuestra que la aplicación sea completamente segura.

## 1. Qué se analizó y con qué

Todas las herramientas se ejecutan en [`pipeline.yml`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/.github/workflows/pipeline.yml). La publicación solo se ejecuta si pasan las demás etapas, y las imágenes de esta versión están publicadas en GHCR.

| Análisis | Herramienta | Resultado actual |
|---|---|---|
| Código (SAST) | SonarQube Cloud, con el informe de Bandit | 0 vulnerabilidades, 0 errores y 0 puntos de seguridad pendientes; cobertura de 97 % |
| Secretos, en todo el historial | Gitleaks | Ninguno |
| Dependencias de Python | pip-audit | Sin vulnerabilidades conocidas |
| Imágenes y `Dockerfile` | Trivy | 0 vulnerabilidades altas o críticas con corrección disponible; sin secretos |
| Aplicación en marcha (DAST) | OWASP ZAP, exploración pasiva | Ninguna alerta alta ni media; una baja |
| Pruebas de seguridad propias | pytest | 400 pruebas aprobadas en total, incluidas las de seguridad |

Los resultados de SonarQube corresponden al análisis de `main` en esa versión. Las cifras de ZAP y el número de pruebas proceden de la ejecución local del mismo día. Cada resultado está en [`testing/resultados.md`](testing/resultados.md).

## 2. Resumen

| ID | Severidad | Vulnerabilidad | CWE | Detectada con | Estado |
|---|---|---|---|---|---|
| V-01 | Alta | Componentes vulnerables en las imágenes | CWE-1395 | Trivy | Corregida |
| V-02 | Alta | Los reportes podían dejar sin servicio a las cajas | CWE-400 | Prueba de carga | Corregida |
| V-03 | Media | Un código de restablecimiento seguía sirviendo tras cambiar la contraseña | CWE-640 | Revisión de código | Corregida |
| V-04 | Media | Se podía probar la contraseña actual muchas veces desde una sesión abierta | CWE-307 | Revisión de código | Corregida |
| V-05 | Media | La instalación de dependencias podía ejecutar código de terceros | CWE-829 | SonarQube Cloud | Corregida |
| V-06 | Media | Carpeta de informes con escritura para todos | CWE-732 | SonarQube Cloud | Corregida |
| V-07 | Media | Los argumentos de un script llegaban a un comando | CWE-88 | SonarQube Cloud | Corregida |
| V-08 | Media | Un script leía la ruta de archivo que se le indicara | CWE-22 | SonarQube Cloud | Corregida |
| V-09 | Baja | Un bloqueo prolongado de la base terminaba en error 500 | CWE-755 | Revisión de código | Corregida |
| V-10 | Baja | Un contenedor podía agotar la memoria o los procesos del servidor | CWE-770 | Revisión de configuración | Corregida |

Cada fila agrupa los avisos con la misma causa. En V-05 a V-08 la severidad corresponde al nivel *Major* que asignó SonarQube. Las demás son una valoración propia. Los CWE se asignaron al redactar este documento.

## 3. Detalle

### V-01. Componentes vulnerables en las imágenes

- **Problema:** la imagen base de Nginx tenía 71 avisos con corrección disponible, 70 altos y uno crítico, en paquetes sin actualizar. La imagen `web` tenía 5 altos en bibliotecas incluidas dentro de `pip`.
- **Impacto:** un atacante podría aprovechar fallos públicos sin necesidad de encontrar uno en la aplicación.
- **Corrección:** [imagen oficial de Nginx, fijada por su huella](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/Dockerfile#L4), y [`pip` retirado de la imagen final](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/Dockerfile#L10-L12).
- **Comprobación:** Trivy devuelve 0 en ambas. El pipeline [se detiene si aparece otra](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/.github/workflows/pipeline.yml#L132-L143).

### V-02. Los reportes podían dejar sin servicio a las cajas

- **Problema:** con 20 reportes anuales a la vez, abrir una venta tardaba hasta 18 segundos.
- **Impacto:** cualquier persona con acceso a reportes podía detener las ventas.
- **Corrección:** [tres reportes simultáneos como máximo](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/deploy/nginx/default.conf#L19-L25) y [tiempo límite por consulta](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/reports/views.py#L46-L56).
- **Comprobación:** repetida con 365 000 ventas, abrir una venta tardó como máximo 0,1 segundos.

### V-03. Códigos de restablecimiento vigentes tras cambiar la contraseña

- **Problema:** un código emitido antes seguía siendo válido.
- **Impacto:** quien tuviera ese código podía deshacer el cambio y tomar la cuenta.
- **Corrección:** el cambio [caduca los códigos pendientes](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/accounts/services.py#L55-L57).
- **Comprobación:** [`test_changing_the_password_expires_pending_codes`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_sessions.py#L204-L215).

### V-04. Intentos sin límite sobre la contraseña actual

- **Problema:** desde una sesión ajena abierta solo frenaba el límite de Nginx.
- **Impacto:** se podía adivinar la contraseña y quedarse con la cuenta.
- **Corrección:** [la sesión se cierra al quinto fallo](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/accounts/confirmation.py#L9-L25).
- **Comprobación:** [`test_guessing_the_current_password_closes_the_session`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_sessions.py#L218-L227).

### V-05. Ejecución de código al instalar dependencias

- **Problema:** `pip` puede ejecutar código de un paquete cuando se distribuye sin compilar.
- **Impacto:** un paquete comprometido actuaría durante la construcción de la imagen o en el pipeline.
- **Corrección:** solo se aceptan paquetes compilados y con su huella, en [el `Dockerfile`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/Dockerfile#L11-L12) y en [el pipeline](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/.github/workflows/pipeline.yml#L38).

### V-06. Carpeta de informes con escritura para todos

- **Problema:** el paso de ZAP abría la carpeta de informes a cualquier usuario del equipo.
- **Impacto:** otro proceso podía alterar un resultado antes de publicarlo.
- **Corrección:** [ZAP recibe una carpeta propia](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/.github/workflows/pipeline.yml#L164-L165).

### V-07. Argumentos de un script dentro de un comando

- **Problema:** `lock.py` copiaba sus argumentos al comando que ejecuta.
- **Impacto:** limitado, porque es una herramienta interna; permitía añadir opciones no previstas.
- **Corrección:** [solo admite `--upgrade`, y no lo copia](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/deploy/scripts/lock.py#L17-L35).

### V-08. Ruta de archivo controlada por argumento

- **Problema:** `sonar_gate.py` aceptaba la ruta del informe que debía leer.
- **Impacto:** limitado, por ser interno; permitía leer otro archivo.
- **Corrección:** [la ruta es fija](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/deploy/scripts/sonar_gate.py#L64).

### V-09. Error 500 ante un bloqueo de la base de datos

- **Problema:** la persona no sabía si su operación se había guardado.
- **Impacto:** podía repetirla o darla por hecha.
- **Corrección:** [respuesta 503 con indicación de reintentar](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/core/middleware.py#L64-L84); nada queda a medias.
- **Comprobación:** [`test_a_busy_database_answers_503_and_saves_nothing`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/integration/test_concurrency.py#L261-L291).

### V-10. Contenedores sin límite de recursos

- **Problema:** un solo contenedor podía agotar la memoria o los procesos.
- **Impacto:** caída de todo el sistema.
- **Corrección:** [límites comunes a todos los contenedores](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/docker-compose.yml#L5-L11). El sistema funciona con ellos; no se ha probado qué ocurre al agotarlos.

## 4. Falsos positivos

SonarQube marcó otras seis vulnerabilidades que se revisaron y descartaron. Se [excluyen por regla y archivo](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/sonar-project.properties#L19-L31), nunca la regla entera.

| Regla | Dónde | Por qué no es una vulnerabilidad |
|---|---|---|
| S2068, tres avisos | Catálogo de auditoría | «password» es el nombre de una acción, no una contraseña |
| S5443 | Configuración de Gunicorn | `/dev/shm` es memoria propia del contenedor |
| S4830 y S5527 | `smoke.py` | Solo consulta el propio equipo, con un certificado autofirmado |

## 5. Avisos aceptados

| Aviso | Motivo |
|---|---|
| ZAP, severidad baja: falta la cabecera HSTS | Desactivada en local, donde obligaría al navegador a usar HTTPS en todo `localhost`. En producción se activa con `DJANGO_HSTS_SECONDS` |
| SonarQube, accesibilidad: uso de `autofocus` | No afecta a la seguridad; agiliza la caja |

## 6. Revisión por categorías OWASP Top 10:2025

| Categoría | Resultado |
|---|---|
| A01 Control de acceso | Sin hallazgos abiertos |
| A02 Configuración insegura | V-06 y V-10, corregidas |
| A03 Cadena de suministro | V-01 y V-05, corregidas |
| A04 Fallos criptográficos | Sin hallazgos abiertos |
| A05 Inyección | V-07 y V-08, corregidas; ninguna en la aplicación |
| A06 Diseño inseguro | V-02, corregida |
| A07 Fallos de autenticación | V-03 y V-04, corregidas. Sin segundo factor: riesgo aceptado |
| A08 Integridad | Sin hallazgos abiertos. Las imágenes no se firman |
| A09 Registro y alertas | Sin alertas externas: riesgo aceptado |
| A10 Condiciones excepcionales | V-09, corregida |

La evidencia de cada categoría está en la [revisión OWASP](security/owasp-top10-2025.md).

## 7. Limitaciones

- ZAP explora sin iniciar sesión. Las pantallas internas dependen de las pruebas propias.
- No se hizo una prueba de penetración ni una revisión independiente.
- El módulo de tarjetas no se ha evaluado contra PCI DSS y no debe usarse con tarjetas reales.
- Los resultados valen para la versión y la fecha indicadas. El pipeline repite los análisis cada semana, porque aparecen vulnerabilidades nuevas en componentes ya publicados.

## 8. Puntuación CVSS y priorización

Se aplica **CVSS v3.1 base** (FIRST) de forma uniforme, por no exigir la consigna una versión concreta. Los seis primeros registros son escenarios de diseño concretos de la matriz STRIDE **antes de los controles**, no vulnerabilidades vigentes demostradas. R-07 corresponde a un hallazgo histórico informado en V-02. Se calculó la puntuación con la fórmula oficial y sus supuestos deben ser revisados por el equipo. Los CVE individuales de V-01 no están identificados en el documento y no se les inventa un vector agregado. CVSS mide severidad técnica; la prioridad P1/P2 incorpora impacto de negocio y exposición.

| ID / origen | CWE | Escenario | Vector CVSS v3.1 completo | Puntaje | Severidad | Prioridad |
|---|---|---|---|---:|---|---|
| R-01 / A07 | [CWE-89](https://cwe.mitre.org/data/definitions/89.html) | Inyección SQL en filtros de reportes, si se concatenara entrada no validada | `CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:H` | 8.8 | Alta | P1 |
| R-02 / A17 | [CWE-915](https://cwe.mitre.org/data/definitions/915.html) | Asignación masiva de rol o estado en formulario, si no se restringen sus campos | `CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:H` | 8.8 | Alta | P1 |
| R-03 / A22 | [CWE-287](https://cwe.mitre.org/data/definitions/287.html) | Registro con identificación ajena, si la aplicación vinculara compras antes de verificar identidad | `CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N` | 7.5 | Alta | P1 |
| R-04 / A20 | [CWE-639](https://cwe.mitre.org/data/definitions/639.html) | IDOR de compras o datos privados en portal de clientes, si se omite el filtro por propietario | `CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:N/A:N` | 6.5 | Media | P1 |
| R-05 / A11 | [CWE-639](https://cwe.mitre.org/data/definitions/639.html) | Consulta de ventas ajenas por un cajero, si se omite la autorización por objeto | `CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:N/A:N` | 6.5 | Media | P2 |
| R-06 / A04 | [CWE-602](https://cwe.mitre.org/data/definitions/602.html) | Manipulación del importe de venta si el servidor aceptara el cálculo del cliente | `CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:N/I:H/A:N` | 6.5 | Media | P1 |
| R-07 / V-02 | [CWE-400](https://cwe.mitre.org/data/definitions/400.html) | Agotamiento de recursos por reportes simultáneos (hallazgo histórico) | `CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:N/I:N/A:H` | 6.5 | Media | P2 |

### Justificación y controles

| ID | Supuesto del vector e impacto | Control a verificar |
|---|---|---|
| R-01 | El usuario con permiso de reportes podría leer y alterar información y afectar el servicio; supone consultas sin controles y el mismo ámbito de autorización. | ORM y filtros permitidos (SEC-05) |
| R-02 | Usuario autenticado sin permisos suficientes modificaría su propio rol dentro del mismo sistema, con impacto en datos y operación. | Campos explícitos, autorización del servicio (SEC-14) |
| R-03 | Registro público; se asume acceso a historial de compra ajeno sin interacción adicional. No se presume alteración ni caída. | Verificación por administrador; cuenta inicialmente sin acceso (SEC-17) |
| R-04 | Cliente autenticado podría consultar datos ajenos; impacto alto de confidencialidad, sin modificación asumida. | Filtro por la cuenta autenticada y 404 (SEC-16) |
| R-05 | Cajero autenticado accedería a datos comerciales de otra cuenta; no se infiere modificación. | visible_sales y 404 (SEC-09) |
| R-06 | Cajero autenticado podría modificar los importes y causar fraude directo sin afectar C o D. | Cálculo en backend y límite de descuento (SEC-04) |
| R-07 | Usuario con privilegios de reportes puede degradar significativamente la operación de caja. A:H supone indisponibilidad importante; se informó latencia de hasta 18 s, no una caída completa. | Límite de reportes y timeout; medición histórica antes y después |


AV:N supone exposición a través del navegador; AC:L, ausencia de condiciones especiales en el escenario definido; UI:N, no se requiere intervención de otra persona; S:U, el impacto permanece en la aplicación y su dominio de autoridad. Los valores PR:N y PR:L distinguen registro público y acceso autenticado de privilegios bajos. Las prioridades P1 exigen regresión antes del despliegue por riesgo de fraude, exposición de información o elevación de privilegios; P2 requiere regresión y verificación operacional. El resultado de las pruebas de seguridad no constituye una garantía de ausencia de vulnerabilidades.

Referencias oficiales: [OWASP Top 10:2025](https://top10.owasp.org/2025/), [FIRST CVSS v3.1 Specification](https://www.first.org/cvss/v3.1/specification-document), [MITRE CWE](https://cwe.mitre.org/).
