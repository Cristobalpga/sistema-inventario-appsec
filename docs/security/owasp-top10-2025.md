# Revisión OWASP Top 10:2025

Fecha: 2026-12-22. La hizo la misma herramienta de IA que escribió el código, así que **no equivale a una auditoría independiente ni a una prueba de penetración**.

| Categoría | Controles comprobados | Evidencia | Resultado |
|---|---|---|---|
| A01 Control de acceso | Rutas cerradas por defecto, permisos por rol, alcance por objeto y CSRF | `test_access.py`, SEC-03, 07, 08, 09 y 10 | Sin hallazgos abiertos |
| A02 Configuración insegura | CSP sin scripts, cabeceras, arranque rechazado con valores de ejemplo, contenedores sin privilegios ni escritura | `test_http.py`, `test_configuration.py`, OPS-02 | Corregido: faltaban límites de memoria y procesos |
| A03 Cadena de suministro | Dependencias con hash, imágenes y Actions fijadas, SBOM y análisis en el pipeline | pip-audit y Trivy sin vulnerabilidades altas con corrección | Corregido: las imágenes traían componentes vulnerables |
| A04 Fallos criptográficos | Argon2id, TLS, códigos guardados como huella, datos sensibles con AES-256-GCM y respaldos con AES-256 | `test_sessions.py`, SEC-15, OPS-01 | Sin hallazgos abiertos |
| A05 Inyección | ORM y consultas parametrizadas, escape automático, CSP y neutralización de fórmulas en CSV | SEC-05, SEC-06 y `tests/e2e/test_browser_security.py` | Sin hallazgos abiertos |
| A06 Diseño inseguro | STRIDE, segregación de funciones, importes calculados en el servidor y límites de reportes | SEC-04, SEC-12, INT-01 e INT-02 | Corregido: los reportes podían detener las cajas |
| A07 Fallos de autenticación | Bloqueo por intentos, respuesta uniforme, sesión única, caducidad, rotación y revocación | SEC-01, 02, 11, 13 y 19 | Corregidos dos hallazgos. Sin MFA: riesgo aceptado |
| A08 Integridad | Tablas de solo inserción; se publican exactamente las imágenes analizadas; sin deserialización insegura | Pruebas de privilegios en PostgreSQL | Sin hallazgos abiertos. Las imágenes no se firman |
| A09 Registro y alertas | Auditoría en la misma transacción, sin secretos | SEC-14 y `test_admin_home_warns_about_recent_failures` | Mejorado: la portada del Administrador avisa de fallos y accesos denegados. No hay alertas externas |
| A10 Condiciones excepcionales | Errores sin detalles internos y reversión completa | SEC-13 y `test_a_busy_database_answers_503_and_saves_nothing` | Corregido: un bloqueo prolongado terminaba en error 500 |

## Hallazgos

| Severidad | Hallazgo | Corrección | Comprobación |
|---|---|---|---|
| Alta | Con 20 reportes anuales a la vez, abrir una venta tardaba hasta 18 s | Tres reportes simultáneos como máximo en Nginx y cuatro hilos por proceso | Medido de nuevo con los mismos datos: 0,1 s. Sin prueba automática |
| Alta | Las dos imágenes incluían componentes con vulnerabilidades altas o críticas ya corregidas, entre ellas Nginx 1.30.6 | Imagen oficial de Nginx 1.30.9 y `pip` fuera de la imagen `web` | Trivy, 0 hallazgos en ambas |
| Media | Un código de restablecimiento emitido antes seguía sirviendo después de cambiar la contraseña | El cambio anula los códigos pendientes | `test_changing_the_password_expires_pending_codes` |
| Media | Desde una sesión ajena abierta se podía probar la contraseña actual sin más freno que el de Nginx | La sesión se cierra al quinto fallo | `test_guessing_the_current_password_closes_the_session` |
| Baja | Un bloqueo prolongado de la base de datos respondía con un error 500 | Respuesta 503 con indicación de reintentar; nada queda a medias | `test_a_busy_database_answers_503_and_saves_nothing` |
| Baja | Un contenedor podía agotar la memoria o los procesos del equipo | Límites en Compose | Contenedores sanos con los límites; agotamiento sin probar |

No quedan hallazgos críticos ni altos conocidos. Los análisis se repiten cada semana, porque aparecen vulnerabilidades nuevas en componentes ya publicados.
