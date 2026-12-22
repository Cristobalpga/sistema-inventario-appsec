"""Catálogo cerrado de permisos. Los roles se guardan en la base; el catálogo, en el código."""

ADMIN = "admin"
CUSTOMER = "cliente"

# Nunca se pueden conceder a un rol distinto de Administrador.
ADMIN_ONLY = {
    "users.view": "Consultar usuarios",
    "users.create": "Crear usuarios",
    "users.update": "Editar usuarios y su rol",
    "users.deactivate": "Activar y desactivar usuarios",
    "roles.view": "Consultar roles y permisos",
    "roles.update": "Modificar permisos de los roles",
    "settings.view": "Consultar la configuración",
    "settings.update": "Modificar la configuración",
    "audit.view": "Consultar la auditoría",
    "audit.export": "Exportar la auditoría",
    "customers.view": "Consultar los datos de clientes",
    "customers.grant_access": "Dar acceso a los clientes",
    "customers.verify": "Verificar la identidad de los clientes",
}

DELEGABLE = {
    "catalog.view": "Consultar productos activos",
    "catalog.view_inactive": "Consultar productos inactivos",
    "catalog.create": "Crear productos y categorías",
    "catalog.update": "Editar productos y categorías",
    "catalog.deactivate": "Activar y desactivar productos y categorías",
    "prices.update": "Modificar precios",
    "stock.view": "Consultar existencias",
    "movements.view": "Consultar movimientos",
    "movements.create": "Registrar entradas y salidas",
    "adjustments.view": "Consultar ajustes",
    "adjustments.create": "Solicitar ajustes",
    "adjustments.approve": "Aprobar ajustes de otras personas",
    "sales.view_own": "Consultar las ventas propias",
    "sales.view_all": "Consultar todas las ventas",
    "sales.create": "Registrar ventas",
    "sales.void": "Anular ventas de otras personas",
    "reports_sales.view": "Consultar reportes de ventas",
    "reports_sales.export": "Exportar reportes de ventas",
    "reports_inventory.view": "Consultar reportes de inventario",
    "reports_inventory.export": "Exportar reportes de inventario",
}

# El Administrador no registra ventas ni movimientos, y tampoco solicita ajustes: así quien
# aprueba o anula es siempre alguien distinto de quien opera.
ADMIN_PERMISSIONS = frozenset(ADMIN_ONLY) | (
    frozenset(DELEGABLE) - {"sales.create", "movements.create", "adjustments.create"}
)

# Solo para cuentas de clientes. El personal no puede recibirlo, ni un cliente otro permiso.
CUSTOMER_ONLY = {
    "portal.view": "Consultar sus propias compras y datos",
    "portal.update": "Editar su contacto y sus tarjetas",
}

# Roles que no se editan ni leen sus permisos de la base.
FIXED = {ADMIN: ADMIN_PERMISSIONS, CUSTOMER: frozenset(CUSTOMER_ONLY)}

ALL = ADMIN_ONLY | DELEGABLE | CUSTOMER_ONLY
