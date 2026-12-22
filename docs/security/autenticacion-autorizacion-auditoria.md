# Autenticación, autorización y auditoría

Diseño aprobado el 2026-12-22.

**Sesiones:**

- Se guardan en PostgreSQL, lo que permite revocarlas de inmediato.
- Cookie `__Host-` con `Secure`, `HttpOnly` y `SameSite=Strict`.
- Expiran tras 30 minutos de inactividad o 10 horas en total.
- El ID cambia al autenticarse; salir elimina la sesión en el servidor.
- Desactivar un usuario o cambiar su rol o contraseña revoca sus sesiones. Si el usuario cambia su propia contraseña, conserva solo la actual, con un ID nuevo.

**Contraseñas:** Argon2id, mínimo de 12 caracteres y rechazo de contraseñas comunes. Sin correo, el Administrador genera un enlace de restablecimiento de un solo uso que expira en 30 minutos.

**Autorización:** todo se deniega por defecto. Cada ruta declara su permiso y una prueba automática falla si alguna no lo hace. El servicio vuelve a comprobar el objeto dentro de la transacción.

**Auditoría:** registra actor, acción, fecha UTC, resultado, recurso, IP e ID de correlación, sin secretos.

- Los eventos de negocio se guardan en la misma transacción que la operación.
- Los intentos denegados se guardan aparte, para que una reversión no los borre.
- La purga por retención usa una cuenta distinta a la de la aplicación.

**Cuentas de base de datos:** propietaria (migraciones), aplicación (mínimos privilegios) y respaldo (solo lectura).
