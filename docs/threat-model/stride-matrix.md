# Matriz STRIDE

Diseño aprobado el 2026-12-22.

Los identificadores de flujo y proceso corresponden a [`dfd.mmd`](../diagrams/dfd.mmd). El estado de cada prueba está en [`../testing/resultados.md`](../testing/resultados.md).

**Criterio:** riesgo = probabilidad (1–3) × impacto (1–3). Bajo: 1–2; medio: 3–4; alto: 6; crítico: 9. Es el riesgo **antes** de los controles.

### Amenazas

| ID | Flujo | Cat. | Escenario | Activo e impacto | P×I | Riesgo |
|---|---|---|---|---|---|---|
| A01 | F1, P1 | S | Se prueban contraseñas filtradas contra el acceso | Cuentas; ventas o cambios fraudulentos | 3×3 | Crítico |
| A02 | F1, P1 | S | Se fija o roba la cookie en un equipo compartido de caja | Sesión; ventas a nombre de otro | 2×3 | Alto |
| A03 | F1, F8 | S | Un sitio externo provoca que un Supervisor anule una venta (CSRF) | Ventas; reversión fraudulenta | 2×3 | Alto |
| A04 | F8, P6 | T | El Cajero altera precio, descuento o total en la solicitud | Ingresos; venta por debajo del precio | 3×3 | Crítico |
| A05 | F11 | T | Dos cajas venden a la vez la última unidad | Existencias; saldo negativo | 3×2 | Alto |
| A06 | F8, P6 | T | Un doble clic o reintento registra dos veces la venta | Ventas y existencias; duplicados | 3×2 | Alto |
| A07 | F9, P7 | T | Se inyecta SQL en filtros u ordenamiento de reportes | Toda la base; lectura o alteración | 2×3 | Alto |
| A08 | F6, P4 | T | Se guarda un script en la descripción del producto (XSS) | Sesión de quien lo consulta; acciones en su nombre | 2×3 | Alto |
| A09 | F13, F14 | R | Un usuario niega un ajuste o altera su registro | Auditoría; pérdida de trazabilidad | 2×3 | Alto |
| A10 | F7, P5 | R | Inventario oculta un faltante con un ajuste sin explicación | Existencias; encubrimiento de pérdidas | 2×3 | Alto |
| A11 | F8, P6 | I | El Cajero cambia el ID de la URL y ve ventas ajenas (IDOR/BOLA) | Ventas; divulgación comercial | 3×2 | Alto |
| A12 | F9, P7 | I | Un rol sin permiso llama directamente a la exportación | Reportes; extracción masiva | 2×3 | Alto |
| A13 | P0, P1 | I | Los errores revelan cuentas, consultas SQL o rutas | Datos internos; facilita otros ataques | 2×2 | Medio |
| A14 | F16, D5 | I | Se copia un respaldo sin cifrar | Toda la información; divulgación total | 2×3 | Alto |
| A15 | F9, P7 | D | Se piden reportes de rangos enormes repetidamente | Disponibilidad; cajas detenidas | 2×2 | Medio |
| A16 | F1, P1 | D | Se bloquean cuentas de cajeros con intentos fallidos | Disponibilidad; no se puede vender | 2×2 | Medio |
| A17 | F5, P3 | E | Se agrega `role` o `is_active` a un formulario | Permisos; control administrativo | 2×3 | Alto |
| A18 | F2–F15 | E | Una dependencia comprometida ejecuta código en `web` | Aplicación y datos; control del servicio | 2×3 | Alto |
| A19 | F17, D6 | I | Se copia la base de datos y se leen tarjetas o datos de clientes | Datos personales y de pago; fraude | 2×3 | Alto |
| A20 | F18, P10 | I | Un cliente cambia un ID o un parámetro para ver compras o datos de otro | Datos personales; divulgación | 3×3 | Crítico |
| A21 | F5, P10 | E | Una cuenta de cliente obtiene permisos del personal | Todo el sistema; control interno | 2×3 | Alto |
| A22 | F18, P10 | S | Alguien se registra con la cédula de otra persona para ver sus compras | Datos personales; suplantación | 3×3 | Crítico |
| A23 | F8, P6 | T | Quien cobra inventa o repite un número de transferencia | Ingresos; caja y auditoría no fiables | 3×2 | Alto |
| A24 | F18, P10 | D | Se crean cuentas en masa o se prueban usuarios desde el registro | Disponibilidad; averiguar quién tiene cuenta | 3×1 | Medio |
| A25 | F1, P1 | S | Se usa la cuenta de otra persona a la vez que ella, o queda abierta en un equipo desatendido | Sesión; operaciones a nombre de otro | 2×3 | Alto |
| A26 | F18, P10 | T | Un cliente cambia o borra la tarjeta de otro | Datos de pago; integridad | 2×3 | Alto |

### Tratamiento y verificación

| ID | Mitigación | Control que se implementará | Prueba |
|---|---|---|---|
| A01 | Frenar intentos y resistir el descifrado | Argon2id, django-axes, límite en Nginx y rechazo de contraseñas comunes | SEC-01: superar el umbral y verificar el bloqueo |
| A02 | Rotar y revocar sesiones | Nuevo ID al entrar, cookie protegida, expiración y revocación | SEC-02: reutilizar una cookie tras salir o expirar |
| A03 | Comprobar el origen de la solicitud | Token CSRF, SameSite y cambios solo por POST | SEC-03: POST sin token recibe 403 |
| A04 | No confiar en importes del cliente | Precio y total calculados en servidor; límite de descuento por rol | SEC-04: enviar importes alterados |
| A05 | Serializar cambios de saldo | `SELECT FOR UPDATE` y `CHECK (quantity >= 0)` | INT-01: ventas paralelas en PostgreSQL |
| A06 | Hacer idempotente el registro | UUID único por usuario y comparación del contenido | INT-02: repetir la misma solicitud en paralelo |
| A07 | Separar datos y consultas | ORM y lista cerrada de filtros y columnas | SEC-05: cargas de inyección en cada filtro |
| A08 | Escapar la salida | Autoescape y CSP sin scripts en línea | SEC-06: guardar un script y comprobar que no se ejecuta |
| A09 | Impedir cambios en los registros | Cuenta de la aplicación sin UPDATE ni DELETE sobre auditoría | SEC-07: intentar modificarla con esa cuenta |
| A10 | Separar funciones | Motivo obligatorio y aprobación por otra persona | SEC-08: intentar aprobar un ajuste propio |
| A11 | Limitar cada consulta al alcance del actor | Filtro por objeto; responde 404 | SEC-09: recorrer ID ajenos con cada rol |
| A12 | Autorizar aparte la exportación | Permiso propio, auditoría y neutralización de fórmulas CSV | SEC-10: cada rol contra cada exportación |
| A13 | Unificar los errores | Mensaje genérico, `DEBUG=False` e ID de correlación | SEC-11: comparar respuestas y forzar errores |
| A14 | Cifrar y restringir | Respaldo cifrado con clave guardada aparte | OPS-01: revisar el cifrado y restaurar |
| A15 | Acotar el trabajo | Paginación, rango máximo y límite de tiempo por consulta | SEC-12: exceder el rango y la frecuencia |
| A16 | Evitar el bloqueo global | Bloqueo temporal por usuario e IP; desbloqueo administrativo | SEC-13: entrar desde otra IP durante el bloqueo |
| A17 | Aceptar solo campos previstos | Campos explícitos y servicio exclusivo para roles | SEC-14: enviar campos privilegiados adicionales |
| A18 | Reducir entrada y alcance | Versiones con hash, escaneo, contenedor sin privilegios y cuenta limitada | OPS-02: revisar análisis, usuario y permisos |
| A19 | Cifrar cada columna y mostrar lo mínimo | AES-256-GCM con la clave fuera de la base, tarjeta enmascarada, sin CVV y consulta auditada | SEC-15: leer las columnas directamente en la base |
| A20 | Partir siempre de la cuenta de la sesión | Consultas filtradas por la cuenta; lo ajeno responde 404 | SEC-16: pedir compras y datos de otro cliente |
| A21 | Separar los dos tipos de cuenta | Rol fijo en el código, sin cambios de rol ni permisos leídos de la base | SEC-16: intentar cambiar el rol y añadir permisos |
| A22 | Verificar la identidad en persona | Cuenta sin compras hasta verificarla; cédula única solo entre verificados | SEC-17: registrarse con la cédula de otro cliente |
| A23 | Generar el número en el servidor | Número aleatorio y único, sin campo para escribirlo ni permiso para cambiarlo | SEC-18: enviar un número propio e intentar modificarlo |
| A24 | Limitar las altas | Límite por IP en Nginx y en la aplicación | SEC-17: superar el límite por hora |
| A25 | Permitir una sola sesión por cuenta y cerrarla sin uso | Entrar cierra la sesión anterior; caducidad a los 15 minutos y pantalla oculta | SEC-19: usar la sesión anterior y entrar varias veces a la vez |
| A26 | Buscar la tarjeta solo entre las propias | Consulta filtrada por la cuenta, comprobación en el servicio y contraseña actual | SEC-20: editar y borrar una tarjeta ajena |
