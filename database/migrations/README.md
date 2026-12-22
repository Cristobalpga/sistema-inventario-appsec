# Migraciones

Django guarda las migraciones junto a cada módulo, en `backend/apps/<módulo>/migrations/`. Esta carpeta solo documenta el procedimiento.

- En Docker las aplica el servicio `migrate`, con la cuenta `inventario_owner`, antes de iniciar `web`.
- Las cuentas de base de datos se crean en [`../init/01_roles.sql`](../init/01_roles.sql) al inicializar el volumen.
- La cuenta de la aplicación no puede cambiar el esquema.

Antes de migrar una base con datos reales, haz un respaldo.
