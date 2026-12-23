# 07. Monitoreo y respuesta a incidentes

**Informe preliminar — no ejecutado aún.** Registrar resultados efectivos tras desplegar la versión aprobada. Nunca simular contra sistemas ajenos ni usar datos reales.

## Monitoreo propuesto
- GET /health: verifica conectividad con la base mediante SELECT 1; devuelve únicamente status ok o unavailable y código HTTP 200/503.
- Workflow Monitoreo: prueba HTTPS validado, estado de salud, cabeceras CSP, HSTS, X-Frame-Options y X-Content-Type-Options; ejecuta cada hora y a demanda. En falla envía correo por SMTP autenticado con TLS. La alerta sintética no equivale a un SIEM ni alerta automáticamente por cada intento de login.
- La aplicación registra auth.login_failed y el indicador locked en la auditoría y en el log operativo JSON, sin contraseña, usuario escrito ni cookie. Correlación por request_id.
- El administrador revisa eventos fallidos y bloqueos; el workflow verifica disponibilidad/cabeceras. Recomendación posterior: detección centralizada por umbral de fallos y alertas externas de autenticación.

## Incidente simulado SEC-01 — intentos fallidos de autenticación

Objetivo: demostrar que un atacante simulado no obtiene acceso y que Axes bloquea el intento después del umbral establecido. Usar una cuenta ficticia exclusiva de prueba y el mismo navegador/IP de prueba. Identificar antes el estado de salud y confirmar que el usuario no está bloqueado. Realizar cinco intentos erróneos manuales; registrar respuestas y detenerse al bloqueo. Verificar que el control responde 429; un sexto intento, solo si es necesario para comprobar contención, debe permanecer bloqueado. No realizar carga indiscriminada. El bloqueo debe durar 15 minutos según configuración. Usar el procedimiento administrativo autorizado o aguardar expiración antes de comprobar recuperación.

| Hora real y zona | Evento | Evidencia esperada | Resultado observado |
|---|---|---|---|
| PENDIENTE | Verificación previa /health | 200, servicio saludable | PENDIENTE |
| PENDIENTE | Intentos fallidos 1–4 | HTTP 400, auth.login_failed locked=False (según versión desplegada) | PENDIENTE |
| PENDIENTE | Quinto intento | HTTP 429 y auth.login_failed locked=True | PENDIENTE |
| PENDIENTE | Contención | Sin sesión autenticada; bloqueo temporal | PENDIENTE |
| PENDIENTE | Recuperación | Tras bloqueo, cuenta ficticia vuelve a iniciar sesión | PENDIENTE |
| PENDIENTE | Ejecución Monitoreo | Success y comprobaciones HTTPS/cabeceras | PENDIENTE |

**Detección:** consultar Logs de Render, buscar auth.login_failed y correlacionar la hora/request_id; contrastar con el módulo de auditoría de la app. **Contención:** bloqueo automático y revisión de intentos; no desactivar Axes. **Erradicación/recuperación:** no se espera intrusión real; restablecer credenciales solo si se sospecha compromiso, esperar/desbloquear conforme al procedimiento autorizado. **Lecciones:** implementar MFA, alertas por autenticación, rate limiting global y validar los límites bajo Render.

## Evidencias obligatorias
- [ ] Enlace a ejecución de Monitoreo verde.
- [ ] Capturas reales del log en docs/evidencias/ (sin tokens, cookies, correo, IP personal o credenciales).
- [ ] Captura del 429 sin datos personales.
- [ ] Prueba controlada de alerta por correo (workflow manual test_alert) y ejecución normal en verde.
- [ ] Hora real, responsable e impacto efectivamente observado. Si una prueba falla, documentar y corregir, no modificar capturas.

No se ha ejecutado el incidente ni se han obtenido resultados propios de Render. Completar este informe antes de entregarlo en la plataforma.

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
localmente. La ejecucion del incidente, las alertas SMTP y el
monitoreo de la aplicacion desplegada en Render siguen pendientes.

El escenario de autenticacion corresponde a STRIDE Spoofing.
Los logs operativos no deben revelar el nombre introducido
durante un intento fallido, credenciales ni tokens.
