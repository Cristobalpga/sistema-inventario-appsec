# Autenticación, autorización y auditoría

Diseño aprobado el 2026-12-22.

**Sesiones:**

- Se guardan en PostgreSQL, lo que permite revocarlas de inmediato.
- Cookie `__Host-` con `Secure`, `HttpOnly` y `SameSite=Strict`.
- Expiran tras 15 minutos de inactividad o 10 horas en total, y hay que volver a entrar.
- Cada cuenta tiene una sola sesión: entrar en otro equipo cierra la anterior y queda en la auditoría.
- Pasados 15 minutos sin uso, el navegador oculta la pantalla.
- El ID cambia al autenticarse; salir elimina la sesión en el servidor.
- Desactivar un usuario o cambiar su rol o contraseña revoca sus sesiones. Si el usuario cambia su propia contraseña, mantiene la actual, con un ID nuevo.

**Contraseñas:** Argon2id, mínimo de 12 caracteres y rechazo de contraseñas comunes. Sin correo, el Administrador genera un código de un solo uso que expira en 30 minutos. También sirve para la primera contraseña de cada usuario, de modo que nadie más la conoce.

**Autorización:** todo se deniega por defecto. Cada ruta declara su permiso y una prueba automática falla si alguna no lo hace. El servicio vuelve a comprobar el objeto dentro de la transacción.

**Auditoría:** registra actor, acción, fecha UTC, resultado, recurso, IP e ID de correlación, sin secretos.

- Los eventos de negocio se guardan en la misma transacción que la operación.
- Los intentos denegados se guardan aparte, para que una reversión no los borre.
- La purga por retención usa una cuenta distinta a la de la aplicación.

**Cuentas de base de datos:** propietaria (migraciones), aplicación (mínimos privilegios) y respaldo (solo lectura).

## Implementación (fase 4a)

| Control | Dónde |
|---|---|
| Cierre por defecto y permiso por ruta | `apps/accounts/access.py` y `AccessMiddleware` |
| Reglas por objeto y segunda comprobación | `apps/accounts/services.py` |
| Sesión asociada al usuario y revocación | `UserSession` y `session_store.py` |
| Sesión única | `_start_session` en `apps/accounts/views.py` |
| Duración absoluta | `SessionLifetimeMiddleware` |
| Bloqueo tras 5 fallos durante 15 minutos, por usuario e IP | django-axes |
| 10 envíos por minuto e IP, con ráfaga de 10, en formularios con contraseña o código | Nginx, zona `auth` |
| Cierre de la sesión tras 5 contraseñas actuales erróneas al cambiarla | `apps/accounts/confirmation.py` |
| Registro de solo inserción | `apps/audit` y permisos de PostgreSQL |

**Consulta y retención (fase 4e):** solo el Administrador consulta y exporta la auditoría. Cada exportación queda registrada con sus filtros y número de filas. `purge_audit` elimina lo anterior a 12 meses y deja constancia; la cuenta de la aplicación no puede ejecutarlo.

**Cambio respecto al diseño:** se usa un código en lugar de un enlace. Un enlace dejaría el secreto en los registros del proxy y en el historial del navegador. La base solo guarda la huella del código.

**Datos que no se registran:** si alguien falla al entrar, la auditoría no guarda el texto que escribió como usuario, porque podría ser su contraseña.
