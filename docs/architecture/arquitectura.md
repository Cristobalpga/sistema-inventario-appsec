# Arquitectura

Diseño aprobado el 2026-12-22.

**Monolito modular**, con tres capas:

- **Vistas:** validan la entrada y exigen permisos.
- **Servicios:** aplican reglas y controlan transacciones.
- **Modelos:** definen datos y restricciones.

Módulos: `accounts`, `catalog`, `inventory`, `sales`, `reports`, `audit` y `core`.

**Arquitectura física:**

| Contenedor | Redes | Puerto expuesto |
|---|---|---|
| `proxy` | borde, aplicación | 443 (8443 en local) |
| `web` | aplicación, datos | Ninguno |
| `db` | datos | Ninguno |
| `migrate` (ejecución única) | datos | Ninguno |
| `dev-certs` (ejecución única, solo local) | ninguna | Ninguno |
| `backup` (previsto para la fase 6) | datos | Ninguno |

**Flujo crítico de una venta:**

1. Se validan sesión, CSRF, permiso y clave de idempotencia.
2. Se abre la transacción y se bloquean las existencias, ordenadas por producto para reducir interbloqueos.
3. Se leen los precios de la base de datos, se calculan los totales y se verifica la disponibilidad.
4. Se guardan venta, líneas, movimientos, saldo y auditoría.
5. Se confirma todo o se revierte todo.

El flujo de datos y los límites de confianza están en [`../diagrams/dfd.mmd`](../diagrams/dfd.mmd).
