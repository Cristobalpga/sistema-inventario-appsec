# 07. Monitoreo y respuesta a incidentes

**Informe de incidente controlado ejecutado el 23 de diciembre de 2026.** Registrar resultados efectivos tras desplegar la versión aprobada. Nunca simular contra sistemas ajenos ni usar datos reales.

## Monitoreo implementado
- GET /health: verifica conectividad con la base mediante SELECT 1; devuelve únicamente status ok o unavailable y código HTTP 200/503.
- Workflow Monitoreo: prueba HTTPS validado, estado de salud, cabeceras CSP, HSTS, X-Frame-Options y X-Content-Type-Options; ejecuta cada hora y a demanda. En falla envía correo por SMTP autenticado con TLS. La alerta sintética no equivale a un SIEM ni alerta automáticamente por cada intento de login.
- La aplicación registra auth.login_failed y el indicador locked en la auditoría y en el log operativo JSON, sin contraseña, usuario escrito ni cookie. Correlación por request_id.
- El administrador revisa eventos fallidos y bloqueos; el workflow verifica disponibilidad/cabeceras. Recomendación posterior: detección centralizada por umbral de fallos y alertas externas de autenticación.

## Incidente simulado SEC-01 — intentos fallidos de autenticación

Objetivo: demostrar que un atacante simulado no obtiene acceso y que Axes bloquea el intento después del umbral establecido. Usar una cuenta ficticia exclusiva de prueba y el mismo navegador/IP de prueba. Identificar antes el estado de salud y confirmar que el usuario no está bloqueado. Realizar cinco intentos erróneos manuales; registrar respuestas y detenerse al bloqueo. Verificar que el control responde 429; un sexto intento, solo si es necesario para comprobar contención, debe permanecer bloqueado. No realizar carga indiscriminada. El bloqueo debe durar 15 minutos según configuración. Usar el procedimiento administrativo autorizado o aguardar expiración antes de comprobar recuperación.

| Hora UTC | Evento | Resultado observado |
|---|---|---|
| 07:38:44 | Verificación /health | HTTP 200 |
| 08:22:58 | Fallo 1 | HTTP 400 |
| 08:23:04 | Fallo 2 | HTTP 400 |
| 08:23:09 | Fallo 3 | HTTP 400 |
| 08:23:15 | Fallo 4 | HTTP 400 |
| 08:23:22 | Fallo 5 | HTTP 429, locked=True |
| Hora no registrada | Recuperación administrativa | Acceso correcto |

**Detección:** consultar Logs de Render, buscar auth.login_failed y correlacionar la hora/request_id; contrastar con el módulo de auditoría de la app. **Contención:** bloqueo automático y revisión de intentos; no desactivar Axes. **Erradicación/recuperación:** no se espera intrusión real; restablecer credenciales solo si se sospecha compromiso, esperar/desbloquear conforme al procedimiento autorizado. **Lecciones:** implementar MFA, alertas por autenticación, rate limiting global y validar los límites bajo Render.

## Evidencias obligatorias
- [ ] Enlace a ejecución de Monitoreo verde.
- [ ] Capturas reales del log en docs/evidencias/ (sin tokens, cookies, correo, IP personal o credenciales).
- [ ] Captura del 429 sin datos personales.
- [ ] Prueba controlada de alerta por correo (workflow manual test_alert) y ejecución normal en verde.
- [ ] Hora real, responsable e impacto efectivamente observado. Si una prueba falla, documentar y corregir, no modificar capturas.

El incidente y el monitoreo fueron ejecutados en Render.

## Eventos de seguridad

Los principales eventos que se deben monitorear son:

| Evento | Riesgo asociado |
|---|---|
| Intentos fallidos de autenticación | Fuerza bruta |
| Accesos denegados | Acceso no autorizado |
| Cambios de roles y permisos | Elevación de privilegios |
| Modificaciones de inventario | Alteración de información |
| Anulación de ventas | Fraude o manipulación |
| Errores del servidor | Afectación de disponibilidad |

Los registros deben incluir fecha, usuario, acción, resultado e identificador de correlación cuando esté disponible.

No se deben registrar contraseñas, tokens de sesión ni datos sensibles.

## Procedimiento de respuesta

3. Procedimiento de respuesta

```mermaid
flowchart TD
    A[Evento sospechoso] --> B[Deteccion]
    B --> C[Analisis y clasificacion]
    C --> D[Contencion]
    D --> E[Erradicacion]
    E --> F[Recuperacion]
    F --> G[Lecciones aprendidas]
```

| Fase | Acción propuesta |
|---|---|
| Detección | Consultar los registros de auditoría e identificar actividades anómalas. |
| Análisis | Determinar el origen, alcance y posible impacto del incidente. |
| Contención | Restringir accesos o invalidar sesiones comprometidas. |
| Erradicación | Corregir la causa del incidente y revisar las configuraciones de seguridad. |
| Recuperación | Restablecer el servicio y verificar su funcionamiento seguro. |
| Lecciones aprendidas | Documentar el incidente y fortalecer los controles preventivos. |

## Responsabilidades

5. Responsabilidades propuestas

- Administrador: revisar los eventos y gestionar cuentas afectadas.
- Equipo de desarrollo: investigar y corregir vulnerabilidades.
- Responsable de seguridad: evaluar el impacto y documentar el incidente.

## Referencias

- [Controles de seguridad](03-controles.md)
- [NIST SP 800-61 Rev. 3](https://doi.org/10.6028/NIST.SP.800-61r3)


## Estado de validacion

El endpoint /health y los ocho smoke tests fueron validados
localmente. El incidente, las alertas SMTP y el monitoreo fueron validados en la aplicación desplegada.

El escenario de autenticacion corresponde a STRIDE Spoofing.
Los logs operativos no deben revelar el nombre introducido
durante un intento fallido, credenciales ni tokens.


## Resultado final del incidente

El escenario corresponde a STRIDE Spoofing.

- Detección: registros JSON de autenticación fallida.
- Contención: bloqueo automático en el quinto intento.
- Recuperación: desbloqueo administrativo autorizado y acceso correcto.
- Impacto observado: no se obtuvo acceso no autorizado.
- [Monitoreo normal](https://github.com/Cristobalpga/sistema-inventario-appsec/actions/runs/51282923581).
- [Alerta controlada](https://github.com/Cristobalpga/sistema-inventario-appsec/actions/runs/51283321190).
- Recepción del correo: confirmada mediante captura del buzón.
- [Cronología y evidencia técnica](evidencias/validacion-produccion.md).

La prueba de alerta SMTP fue independiente del incidente de
autenticación. No se afirma que exista un SIEM ni una alerta
automática por cada intento fallido de inicio de sesión.

## Evidencias del incidente

- [Extracto de logs](evidencias/incidente-logs.txt)
- [Correo de alerta recibido](evidencias/alerta-smtp.png)
- [Captura del bloqueo](evidencias/incidente-bloqueo.png)
