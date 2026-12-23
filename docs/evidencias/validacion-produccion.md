
# Validación de producción

Fecha: 23 de diciembre de 2026.
Responsable de las pruebas: Alcides Espinosa (Utp-AE).

## Despliegue

- [Aplicación pública](https://appsec-inventario.onrender.com).
- [Pipeline de producción](https://github.com/Cristobalpga/sistema-inventario-appsec/actions/runs/51274548797).
- [Commit desplegado](https://github.com/Cristobalpga/sistema-inventario-appsec/commit/2dd6f4cbfec5b64d8aaaa632a657d5b8e46d0488).
- Publicación mediante GHCR y despliegue automatizado en Render.
- Pipeline exitoso según la confirmación del responsable.
- Pendiente adjuntar captura del digest exacto de esta ejecución.

## Validación HTTPS

| Prueba | Resultado |
|---|---|
| GET /health | HTTP 200, status ok |
| GET /entrar/ | HTTP 200 |
| HSTS | max-age=31536000 |
| CSP | Política restrictiva, default-src 'none' |
| X-Frame-Options | DENY |
| X-Content-Type-Options | nosniff |
| Cookie CSRF | Secure, HttpOnly, SameSite=Strict |
| Cache-Control | no-store |

## PostgreSQL y mínimo privilegio

La conexión de prueba del usuario de aplicación utilizó TLS 1.3.
Se verificaron los siguientes permisos:

| Permiso | Resultado |
|---|---|
| SUPERUSER | No |
| CREATEDB | No |
| CREATEROLE | No |
| CREATE sobre esquema public | No |
| Límite de conexiones | 10 |
| SELECT en tabla de auditoría | Permitido |
| INSERT en tabla de auditoría | Permitido |
| UPDATE en tabla de auditoría | Denegado |
| DELETE en tabla de auditoría | Denegado |

La conexión externa de prueba empleó sslmode=require.
No se acreditó validación verify-full del certificado.
Debe verificarse la restricción del acceso externo a la base.

## Monitoreo y alertas

- [Monitoreo normal](https://github.com/Cristobalpga/sistema-inventario-appsec/actions/runs/51282923581): exitoso.
- [Simulación controlada de fallo](https://github.com/Cristobalpga/sistema-inventario-appsec/actions/runs/51283321190): fallo esperado.
- La etapa de envío de alerta SMTP terminó correctamente.
- Se confirmó la recepción del mensaje en el buzón de prueba.
- La alerta incluye el enlace a GitHub Actions y no incluye
  credenciales, cookies, tokens ni datos de clientes.

La alerta de disponibilidad y cabeceras HTTPS no equivale a
una alerta automática por intentos fallidos de autenticación.

## Incidente controlado de autenticación

Prueba realizada sobre una cuenta ficticia autorizada.

| Hora UTC | Evento | Respuesta | Bloqueo |
|---|---|---|---|
| 08:22:58 | Intento fallido 1 | 400 | False |
| 08:23:04 | Intento fallido 2 | 400 | False |
| 08:23:09 | Intento fallido 3 | 400 | False |
| 08:23:15 | Intento fallido 4 | 400 | False |
| 08:23:22 | Intento fallido 5 | 429 | True |

Tiempo transcurrido entre el primer fallo y el bloqueo:
aproximadamente 24.4 segundos.

La cuenta fue desbloqueada administrativamente y se confirmó
el acceso posterior con credenciales correctas.
No se midió la duración completa del bloqueo automático.
No se observó acceso no autorizado en esta secuencia.
