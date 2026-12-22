# Modelo de datos

Diseño aprobado el 2026-12-22.

```mermaid
erDiagram
  USER }o--|| ROLE : "tiene"
  ROLE }o--o{ PERMISSION : "concede"
  USER ||--o{ SESSION : "abre"
  CUSTOMER ||--o{ CARD : "tiene"
  CUSTOMER |o--o{ SALE : "compra"
  USER |o--o| CUSTOMER : "accede como"
  CATEGORY ||--o{ PRODUCT : "clasifica"
  PRODUCT ||--|| STOCK : "tiene saldo"
  PRODUCT ||--o{ STOCK_MOVEMENT : "registra"
  PRODUCT ||--o{ PRICE_HISTORY : "conserva"
  USER ||--o{ STOCK_MOVEMENT : "ejecuta"
  USER ||--o{ SALE : "registra"
  SALE ||--|{ SALE_LINE : "contiene"
  PRODUCT ||--o{ SALE_LINE : "se vende en"
  SALE |o--o{ STOCK_MOVEMENT : "origina"
  SALE ||--o| SALE_VOID : "se anula con"
  USER ||--o{ SALE_VOID : "autoriza"
  USER |o--o{ AUDIT_EVENT : "actúa en"
  PRODUCT ||--o{ ADJUSTMENT_REQUEST : "se ajusta con"
  USER ||--o{ ADJUSTMENT_REQUEST : "solicita o aprueba"
  ADJUSTMENT_REQUEST |o--o| STOCK_MOVEMENT : "genera al aprobarse"
```

**Restricciones principales:**

- **Importes:** `NUMERIC`, nunca coma flotante; precios mayores o iguales a cero.
- **SKU:** único sin distinguir mayúsculas, incluso si el producto está inactivo.
- **Líneas de venta:** guardan nombre, precio e impuesto del momento de la venta.
- **Datos sensibles:** tarjetas, cédula, teléfono, dirección y número de transferencia se guardan cifrados. La cédula y el número de transferencia tienen además un índice con clave, para buscarlos o exigir que sean únicos. Una venta puede tener un cliente, y un cliente, una cuenta para entrar al portal.
- **Movimientos:** no se editan; un error se corrige con otro movimiento.
- **Anulación:** única por venta; repone existencias y conserva la venta original.
- **Borrado:** usuarios, productos y ventas no se eliminan físicamente.
- **Identificadores:** UUID en las URL; complementa la autorización, no la sustituye.
