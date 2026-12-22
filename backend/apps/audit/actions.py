"""Catálogo cerrado de acciones auditadas, con el nombre que se muestra."""

ACTIONS = {
    "access.denied": "Acceso denegado",
    "adjustments.approved": "Ajuste aprobado",
    "adjustments.rejected": "Ajuste rechazado",
    "adjustments.requested": "Ajuste solicitado",
    "audit.purged": "Auditoría antigua eliminada",
    "auth.code_redeemed": "Código de acceso usado",
    "auth.code_rejected": "Código de acceso rechazado",
    "auth.login": "Inicio de sesión",
    "auth.login_failed": "Inicio de sesión fallido",
    "auth.logout": "Cierre de sesión",
    "auth.password_change_failed": "Cambio de contraseña fallido",
    "auth.password_changed": "Contraseña cambiada",
    "auth.session_expired": "Sesión caducada",
    "auth.session_revoked": "Sesión cerrada por contraseñas erróneas",
    "categories.activated": "Categoría activada",
    "categories.created": "Categoría creada",
    "categories.deactivated": "Categoría desactivada",
    "categories.updated": "Categoría modificada",
    "customers.access_granted": "Acceso de cliente creado",
    "customers.own_data_viewed": "Datos propios consultados",
    "customers.viewed": "Datos de clientes consultados",
    "inventory.minimum_changed": "Mínimo modificado",
    "inventory.movement": "Entrada o salida",
    "products.activated": "Producto activado",
    "products.created": "Producto creado",
    "products.deactivated": "Producto desactivado",
    "products.price_changed": "Precio modificado",
    "products.updated": "Producto modificado",
    "reports.exported": "Reporte exportado",
    "roles.discount_changed": "Descuento de rol modificado",
    "roles.permissions_changed": "Permisos de rol modificados",
    "sales.created": "Venta registrada",
    "sales.voided": "Venta anulada",
    "users.activated": "Usuario activado",
    "users.code_issued": "Código de acceso generado",
    "users.created": "Usuario creado",
    "users.deactivated": "Usuario desactivado",
    "users.role_changed": "Rol de usuario modificado",
    "users.unlocked": "Usuario desbloqueado",
    "users.updated": "Usuario modificado",
}

# En el orden en que se leen: PostgreSQL no conserva el de los objetos JSON.
DETAILS = {
    "before": "antes",
    "after": "después",
    "added": "añadidos",
    "removed": "quitados",
    "fields": "campos",
    "role": "rol",
    "product": "producto",
    "kind": "tipo",
    "delta": "cantidad",
    "balance": "saldo",
    "reason": "motivo",
    "total": "total",
    "discount_rate": "descuento",
    "products": "productos",
    "report": "reporte",
    "rows": "filas",
    "filters": "filtros",
    "deleted": "eliminados",
}


def describe(details: dict) -> str:
    order = list(DETAILS)
    known = sorted(details.keys() & DETAILS.keys(), key=order.index)
    names = known + sorted(details.keys() - DETAILS.keys())
    return "; ".join(f"{DETAILS.get(name, name)}: {details[name]}" for name in names)
