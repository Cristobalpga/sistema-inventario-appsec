# Matriz de permisos (RBAC)

Diseño aprobado el 2026-12-22.

**C** crear · **R** consultar · **U** actualizar · **D** desactivar · **A** aprobar · **N** anular · **X** exportar · **—** sin acceso

| Recurso | Administrador | Supervisor | Inventario | Cajero | Cliente |
|---|---|---|---|---|---|
| Usuarios | C R U D | — | — | — | — |
| Roles y permisos | R U | — | — | — | — |
| Configuración | R U | — | — | — | — |
| Productos y categorías | C R U D | R | C R U D | R (activos) | — |
| Precios | R U | R | R U | R | — |
| Existencias | R | R | R | R (disponibilidad) | — |
| Entradas y salidas | R | R | C R | — | — |
| Ajustes | R A | R A | C R | — | — |
| Ventas | R N | C R N | — | C R (propias) | R (sus compras) |
| Reportes de ventas | R X | R X | — | — | — |
| Reportes de inventario | R X | R X | R X | — | — |
| Auditoría | R X | — | — | — | — |
| Clientes y tarjetas | R | — | — | — | R (sus datos) U (contacto) C U D (sus tarjetas) |
| Acceso y verificación de clientes | C A | — | — | — | — |

**Reglas por objeto:**

- Nadie aprueba su propio ajuste ni anula su propia venta.
- Cada usuario puede cambiar su propia contraseña, pero no su rol ni su estado.
- El último Administrador activo no se puede desactivar ni degradar.
- Los permisos administrativos no se pueden delegar a otros roles.
- El Administrador no registra ventas, para separar funciones.
- Un cliente solo consulta sus propias compras y datos, edita su teléfono y su dirección, y gestiona sus tarjetas. Su cuenta no puede pasar a otro rol, ni una del personal al rol Cliente.

En una empresa muy pequeña, estas reglas exigen al menos **dos personas** con facultades de aprobación o anulación.

## Implementación (fase 4a)

- El catálogo de permisos es cerrado y está en `apps/accounts/permissions.py`.
- Los permisos del Administrador son fijos. Los de los demás roles se editan en **Roles**.
- Los permisos sobre usuarios, roles, configuración y auditoría no se pueden conceder a otros roles, ni siquiera insertándolos en la base de datos.
- `tests/security/test_access.py` contiene una copia independiente de esta matriz y falla si los valores iniciales cambian.
- El descuento máximo de cada rol se edita en su ficha: 5 % para Cajero y 20 % para Supervisor.
- `sales.view_all` amplía `sales.view_own`: para abrir la sección de ventas hacen falta ambos.
