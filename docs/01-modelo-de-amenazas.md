# 01. Modelo de amenazas

| | |
|---|---|
| Sistema | Inventario y ventas para una pequeña empresa, con portal de clientes |
| Método | STRIDE sobre un diagrama de flujo de datos (DFD) |
| Fecha | 2026-12-22 |
| Versión analizada | [`7747c37`](https://github.com/Cristobalpga/sistema-inventario-appsec/commit/7747c37daab275cdd00980bcb21f7acdc3fa4b92) |

Documentos relacionados: [análisis de vulnerabilidades](02-analisis-de-vulnerabilidades.md) y [controles](03-controles.md).

## 1. Alcance

**Incluye** la aplicación web, la base de datos, el proxy, los respaldos y el despliegue con Docker Compose.

**No incluye** el equipo de cada persona, la red de la empresa, la cuenta de GitHub ni el sistema operativo del servidor. Se supone que el servidor está actualizado y que solo el operador tiene acceso a él.

Los datos de clientes y tarjetas son ficticios.

## 2. Qué se protege

La criticidad es una valoración del impacto de pérdida de confidencialidad (C), integridad (I) y disponibilidad (D): A = alto, M = medio, B = bajo. Crítico significa que comprometer el activo puede afectar varias funciones fundamentales del negocio; alto significa impacto significativo; medio, recuperable con impacto limitado. No equivale a CVSS.

| Activo | C | I | D | Criticidad | Justificación |
|---|---|---|---|---|---|
| Cuentas, roles y sesiones | A | A | A | Crítica | Suplantación, acceso indebido y pérdida de control de la aplicación |
| Datos ficticios de clientes y tarjetas | A | A | M | Crítica | Representan información personal y de pago; confidencialidad y exactitud |
| Ventas, precios y descuentos | A | A | A | Crítica | Fraude, pérdida de ingresos y paralización de caja |
| Productos y existencias | M | A | A | Alta | Saldo incorrecto, desabastecimiento o ventas imposibles |
| Auditoría | A | A | M | Alta | Pérdida de trazabilidad y evidencia; puede incluir identificadores técnicos |
| Claves de cifrado, secretos de Django y credenciales de BD | A | A | A | Crítica | Su compromiso permite descifrado, suplantación o acceso masivo |
| Respaldos cifrados | A | A | A | Crítica | Filtración o imposibilidad de restaurar datos |
| Código, dependencias, pipeline e imágenes GHCR | M | A | A | Crítica | Cambios maliciosos pueden comprometer la versión desplegada |
| Proxy, Gunicorn y PostgreSQL | M | A | A | Alta | Interrupción de servicio, manipulación o acceso no autorizado |

## 3. Quién interactúa

| Actor | Confianza | Puede |
|---|---|---|
| Persona anónima | Ninguna | Iniciar sesión, crear una cuenta de cliente o usar un código de un solo uso |
| Cliente | Baja | Ver sus compras y gestionar sus datos y tarjetas |
| Cajero | Media | Registrar ventas y ver las propias |
| Inventario | Media | Gestionar productos y existencias |
| Supervisor | Media | Ver y anular ventas ajenas, aprobar ajustes y ver reportes |
| Administrador | Alta | Gestionar usuarios, roles y clientes, y consultar la auditoría |
| Operador | Alta | Administrar el servidor, las migraciones y los respaldos |

La [matriz de permisos](security/rbac.md) detalla cada rol.

## 4. Diagrama de flujo de datos

![DFD de la aplicación en Docker Compose, con fronteras de confianza](diagrams/dfd.png)

La imagen corresponde al DFD existente del informe del equipo de 22 de diciembre de 2026. El Mermaid siguiente conserva su representación editable. El DFD debe actualizarse al aprobar el diseño de Render.

```mermaid
flowchart LR
  subgraph TB0["Zona no confiable: navegador e Internet"]
    U1["E1 Administrador"]
    U2["E2 Supervisor"]
    U3["E3 Inventario"]
    U4["E4 Cajero"]
    U5["E6 Cliente"]
  end
  subgraph TB1["Límite 1: red de borde"]
    P0("P0 Proxy TLS")
  end
  subgraph TB2["Límite 2: red interna de aplicación"]
    P1("P1 Autenticación y sesiones")
    P2("P2 Autorización RBAC y por objeto")
    P3("P3 Usuarios y roles")
    P4("P4 Catálogo")
    P5("P5 Inventario")
    P6("P6 Ventas")
    P7("P7 Reportes y exportación")
    P8("P8 Auditoría")
    P9("P9 Clientes y tarjetas")
    P10("P10 Portal de clientes")
  end
  subgraph TB3["Límite 3: red de datos"]
    D1[("D1 Usuarios, roles y sesiones")]
    D2[("D2 Productos y existencias")]
    D3[("D3 Ventas y movimientos")]
    D4[("D4 Auditoría, solo inserción")]
    D6[("D6 Clientes y tarjetas, cifrados")]
  end
  subgraph TB4["Límite 4: operación"]
    OP["E5 Operador"]
    BK[("D5 Respaldos cifrados")]
  end
  U1 & U2 & U3 & U4 & U5 -->|"F1 HTTPS: credenciales, formularios, cookie"| P0
  P0 -->|"F2 HTTP interno"| P1
  P1 -->|"F3 credenciales y sesión"| D1
  P1 -->|"F4 identidad verificada"| P2
  P2 -->|"F5 alta, roles, estado"| P3
  P2 -->|"F6 productos y precios"| P4
  P2 -->|"F7 entradas, salidas, ajustes"| P5
  P2 -->|"F8 venta, anulación"| P6
  P2 -->|"F9 filtros, exportación"| P7
  P3 --> D1
  P4 --> D2
  P5 -->|"F10 saldo y movimiento"| D2
  P5 --> D3
  P6 -->|"F11 transacción: venta y existencias"| D3
  P6 --> D2
  P7 -->|"F12 solo lectura"| D3
  P7 --> D2
  P2 -->|"F17 consulta de clientes"| P9
  P9 --> D6
  P2 -->|"F18 registro, compras y datos propios"| P10
  P10 --> D3
  P10 --> D6
  P1 & P3 & P4 & P5 & P6 & P7 & P9 & P10 -->|"F13 eventos"| P8
  P8 -->|"F14 INSERT"| D4
  OP -->|"F15 migraciones y respaldo"| D3
  D1 & D2 & D3 & D4 & D6 -->|"F16 volcado"| BK
```

### Límites de confianza

| Límite | Qué cruza | Protección principal |
|---|---|---|
| Internet → proxy | Credenciales, formularios y cookies | HTTPS, límite de solicitudes y de tamaño |
| Proxy → aplicación | Solicitudes ya filtradas | Red interna; el proxy sobrescribe la IP y el protocolo |
| Aplicación → datos | Consultas y transacciones | Red separada y cuenta con privilegios mínimos |
| Operación → datos | Migraciones y respaldos | Cuentas distintas a la de la aplicación; respaldo cifrado |

## 5. Cómo se calcula el riesgo

Riesgo = probabilidad (1 a 3) × impacto (1 a 3), **antes** de aplicar los controles.

| Resultado | Nivel | Amenazas |
|---|---|---|
| 9 | Crítico | 4 |
| 6 | Alto | 18 |
| 3 o 4 | Medio | 4 |
| 1 o 2 | Bajo | 0 |

Los valores son una estimación, no una medición.

## 6. Amenazas y controles

Son 26. Cada una tiene una prueba, enlazada en la última columna.

### Suplantación (S)

| ID | Flujo | Amenaza | Impacto | Riesgo | Control | Prueba |
|---|---|---|---|---|---|---|
| A01 | F1, P1 | Se prueban contraseñas filtradas contra el acceso | Cuentas; ventas o cambios fraudulentos | Crítico (3×3) | Argon2id, django-axes, límite en Nginx y rechazo de contraseñas comunes | [SEC-01](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_sessions.py#L32-L36) |
| A02 | F1, P1 | Se fija o roba la cookie en un equipo compartido de caja | Sesión; ventas a nombre de otro | Alto (2×3) | Nuevo ID al entrar, cookie protegida, expiración y revocación | [SEC-02](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_sessions.py#L107-L113) |
| A03 | F1, F8 | Un sitio externo provoca que un Supervisor anule una venta (CSRF) | Ventas; reversión fraudulenta | Alto (2×3) | Token CSRF, SameSite y cambios solo por POST | [SEC-03](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_sessions.py#L149-L153) |
| A22 | F18, P10 | Alguien se registra con la cédula de otra persona para ver sus compras | Datos personales; suplantación | Crítico (3×3) | Cuenta sin compras hasta verificarla; cédula única solo entre verificados | [SEC-17](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_portal.py#L184-L196) |
| A25 | F1, P1 | Se usa la cuenta de otra persona a la vez que ella, o queda abierta en un equipo desatendido | Sesión; operaciones a nombre de otro | Alto (2×3) | Entrar cierra la sesión anterior; caducidad a los 15 minutos y pantalla oculta | [SEC-19](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_sessions.py#L230-L241) |

### Manipulación (T)

| ID | Flujo | Amenaza | Impacto | Riesgo | Control | Prueba |
|---|---|---|---|---|---|---|
| A04 | F8, P6 | El Cajero altera precio, descuento o total en la solicitud | Ingresos; venta por debajo del precio | Crítico (3×3) | Precio y total calculados en servidor; límite de descuento por rol | [SEC-04](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_sales.py#L30-L35) |
| A05 | F11 | Dos cajas venden a la vez la última unidad | Existencias; saldo negativo | Alto (3×2) | `SELECT FOR UPDATE` y `CHECK (quantity >= 0)` | [INT-01](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/integration/test_concurrency.py#L194-L200) |
| A06 | F8, P6 | Un doble clic o reintento registra dos veces la venta | Ventas y existencias; duplicados | Alto (3×2) | UUID único por usuario y comparación del contenido | [INT-02](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/integration/test_concurrency.py#L219-L223) |
| A07 | F9, P7 | Se inyecta SQL en filtros u ordenamiento de reportes | Toda la base; lectura o alteración | Alto (2×3) | ORM y lista cerrada de filtros y columnas | [SEC-05](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_reports.py#L50-L63) |
| A08 | F6, P4 | Se guarda un script en la descripción del producto (XSS) | Sesión de quien lo consulta; acciones en su nombre | Alto (2×3) | Autoescape y CSP sin scripts en línea | [SEC-06](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_catalog.py#L17-L36) |
| A23 | F8, P6 | Quien cobra inventa o repite un número de transferencia | Ingresos; caja y auditoría no fiables | Alto (3×2) | Número aleatorio y único, sin campo para escribirlo ni permiso para cambiarlo | [SEC-18](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_sales.py#L238-L273) |
| A26 | F18, P10 | Un cliente cambia o borra la tarjeta de otro | Datos de pago; integridad | Alto (2×3) | Consulta filtrada por la cuenta, comprobación en el servicio y contraseña actual | [SEC-20](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_portal.py#L340-L353) |

### Repudio (R)

| ID | Flujo | Amenaza | Impacto | Riesgo | Control | Prueba |
|---|---|---|---|---|---|---|
| A09 | F13, F14 | Un usuario niega un ajuste o altera su registro | Auditoría; pérdida de trazabilidad | Alto (2×3) | Cuenta de la aplicación sin UPDATE ni DELETE sobre auditoría | [SEC-07](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_access.py#L193-L203) |
| A10 | F7, P5 | Inventario oculta un faltante con un ajuste sin explicación | Existencias; encubrimiento de pérdidas | Alto (2×3) | Motivo obligatorio y aprobación por otra persona | [SEC-08](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_inventory.py#L18-L38) |

### Divulgación de información (I)

| ID | Flujo | Amenaza | Impacto | Riesgo | Control | Prueba |
|---|---|---|---|---|---|---|
| A11 | F8, P6 | El Cajero cambia el ID de la URL y ve ventas ajenas (IDOR/BOLA) | Ventas; divulgación comercial | Alto (3×2) | Filtro por objeto; responde 404 | [SEC-09](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_sales.py#L85-L96) |
| A12 | F9, P7 | Un rol sin permiso llama directamente a la exportación | Reportes; extracción masiva | Alto (2×3) | Permiso propio, auditoría y neutralización de fórmulas CSV | [SEC-10](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_reports.py#L66-L75) |
| A13 | P0, P1 | Los errores revelan cuentas, consultas SQL o rutas | Datos internos; facilita otros ataques | Medio (2×2) | Mensaje genérico, `DEBUG=False` e ID de correlación | [SEC-11](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_sessions.py#L63-L77) |
| A14 | F16, D5 | Se copia un respaldo sin cifrar | Toda la información; divulgación total | Alto (2×3) | Respaldo cifrado con clave guardada aparte | [OPS-01](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/.github/workflows/pipeline.yml#L147-L161) |
| A19 | F17, D6 | Se copia la base de datos y se leen tarjetas o datos de clientes | Datos personales y de pago; fraude | Alto (2×3) | AES-256-GCM con la clave fuera de la base, tarjeta enmascarada, sin CVV y consulta auditada | [SEC-15](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_sales.py#L198-L235) |
| A20 | F18, P10 | Un cliente cambia un ID o un parámetro para ver compras o datos de otro | Datos personales; divulgación | Crítico (3×3) | Consultas filtradas por la cuenta; lo ajeno responde 404 | [SEC-16](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_portal.py#L23-L53) |

### Denegación de servicio (D)

| ID | Flujo | Amenaza | Impacto | Riesgo | Control | Prueba |
|---|---|---|---|---|---|---|
| A15 | F9, P7 | Se piden reportes de rangos enormes repetidamente | Disponibilidad; cajas detenidas | Medio (2×2) | Paginación, rango máximo y límite de tiempo por consulta | [SEC-12](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_reports.py#L129-L135) |
| A16 | F1, P1 | Se bloquean cuentas de cajeros con intentos fallidos | Disponibilidad; no se puede vender | Medio (2×2) | Bloqueo temporal por usuario e IP; desbloqueo administrativo | [SEC-13](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_sessions.py#L56-L60) |
| A24 | F18, P10 | Se crean cuentas en masa o se prueban usuarios desde el registro | Disponibilidad; averiguar quién tiene cuenta | Medio (3×1) | Límite por IP en Nginx y en la aplicación | [SEC-17](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_portal.py#L216-L222) |

### Elevación de privilegios (E)

| ID | Flujo | Amenaza | Impacto | Riesgo | Control | Prueba |
|---|---|---|---|---|---|---|
| A17 | F5, P3 | Se agrega `role` o `is_active` a un formulario | Permisos; control administrativo | Alto (2×3) | Campos explícitos y servicio exclusivo para roles | [SEC-14](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_access.py#L162-L169) |
| A18 | F2–F15 | Una dependencia comprometida ejecuta código en `web` | Aplicación y datos; control del servicio | Alto (2×3) | Versiones con hash, escaneo, contenedor sin privilegios y cuenta limitada | [OPS-02](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/.github/workflows/pipeline.yml#L128-L143) |
| A21 | F5, P10 | Una cuenta de cliente obtiene permisos del personal | Todo el sistema; control interno | Alto (2×3) | Rol fijo en el código, sin cambios de rol ni permisos leídos de la base | [SEC-16](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_portal.py#L95-L109) |

## 7. Riesgos que permanecen

| Riesgo | Situación |
|---|---|
| Una contraseña robada permite entrar, porque no hay segundo factor | Aceptado para la demostración; necesario antes de usar datos reales |
| Quien controle el servidor puede leer la clave de cifrado o alterar la auditoría | Aceptado; en producción conviene un gestor de secretos y una copia externa de la auditoría |
| Un Supervisor puede anular la venta de otra persona y quedarse con el cobro | Mitigado con motivo obligatorio y auditoría; hay que revisar las anulaciones |
| Un ataque lento desde muchas direcciones evita el bloqueo por usuario e IP | Mitigado con contraseñas de 12 caracteres y registro de fallos |
| El registro avisa si un nombre de usuario ya existe | Mitigado con límites por IP; no hay CAPTCHA |
| Una sola instancia no ofrece alta disponibilidad | Aceptado |

La lista completa está en [riesgos residuales](security/riesgos-residuales.md).

## 8. Cuándo revisarlo

Al añadir un rol, una entrada de datos, un servicio externo o un nuevo tipo de dato personal, y después de cualquier incidente.
