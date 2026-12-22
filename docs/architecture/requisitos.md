# Alcance, requisitos y supuestos

Diseño aprobado el 2026-12-22.

**Funcional:** usuarios y permisos, productos, inventario, ventas, reportes, auditoría, consulta de clientes y portal de clientes (RF-01 a RF-08). El portal incluye el registro de clientes nuevos y la edición del teléfono y la dirección.

**No funcional:**

| Tema | Criterio |
|---|---|
| Integridad | Venta, existencias, movimientos y auditoría se confirman juntos o no se confirma nada |
| Seguridad | Autorización en backend, mínimo privilegio y controles probados |
| Escala | Hasta 30 usuarios simultáneos, 10 000 productos y 1000 ventas al día |
| Rendimiento | p95 menor a 500 ms en operaciones comunes |
| Recuperación | Respaldo diario: pérdida máxima de 24 h, restauración en menos de 4 h |

**Activos principales:** credenciales y sesiones, precios, existencias, ventas, auditoría, respaldos y secretos.

**Fuera de alcance:** facturación electrónica, pasarela de pagos, compras a proveedores, devoluciones parciales y varias sucursales. Los clientes se añadieron después, solo con datos ficticios.

## Valores por defecto aprobados

| # | Pregunta | Valor por defecto |
|---|---|---|
| 1 | ¿Moneda, tasa de impuesto y precios con impuesto incluido? | Una moneda; tasa configurable por producto; precios sin impuesto |
| 2 | ¿Quién aplica descuentos? | Cajero hasta 5 %, Supervisor hasta 20 %; límites configurables |
| 3 | ¿Qué ventas ve el Cajero? | Solo las propias |
| 4 | ¿Los ajustes de inventario requieren aprobación? | Sí, de otra persona |
| 5 | ¿Hay una sola ubicación de inventario? | Sí |
| 6 | ¿Cuánto se conserva la auditoría? | 12 meses en línea; validar contra la normativa local |
