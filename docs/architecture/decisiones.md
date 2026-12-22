# Decisiones técnicas

Diseño aprobado el 2026-12-22.

## Selección tecnológica

| Opción | A favor | En contra |
|---|---|---|
| **Django** | Sesiones, CSRF, ORM, migraciones, Argon2 y permisos integrados | Convenciones más rígidas |
| FastAPI | Ligero y bien tipado | Sesiones, CSRF y permisos se deben ensamblar |
| NestJS | Buena estructura modular | Más dependencias; requiere integrar ORM y sesiones |
| Express | Flexible | Casi todos los controles quedan a cargo del equipo |

**Selección: Django 5.2 LTS.** Es la opción con menos código de seguridad propio.

| Componente | Elección | Razón |
|---|---|---|
| Lenguaje | Python 3.13 | Compatible y mantenido |
| Framework | Django 5.2.20 | Soporte de seguridad hasta abril de 2028; la serie 6.1 es más nueva, pero no es LTS |
| Base de datos | PostgreSQL 18 | Bloqueo por fila y restricciones; evito la 19.0 por ser la primera entrega de su rama |
| Interfaz | Plantillas de Django y JavaScript mínimo | Evita una API pública, CORS y un segundo stack |
| Proxy | Nginx sin privilegios | TLS, archivos estáticos y límites de tasa y tamaño |
| Autenticación | Sesiones de Django, argon2-cffi y django-axes | Revocación en servidor y límite de intentos |

No incluyo Redis, Celery, JWT, SPA ni microservicios: ningún requisito los justifica. El admin de Django quedará deshabilitado, porque permitiría eludir las reglas de negocio.

## Decisiones de la fase 3

| Decisión | Motivo |
|---|---|
| Compose local usa la configuración de producción (`config.settings.prod`) | Los controles se prueban en condiciones casi iguales a las reales |
| La cuenta de la aplicación recibe solo `SELECT` e `INSERT` por defecto | Un permiso olvidado produce un error visible, no un acceso excesivo |
| Los archivos estáticos se copian en la imagen de Nginx | Evita un volumen compartido y servirlos desde Python |
| `uv` genera los bloqueos | Produce hashes válidos para Linux, macOS y Windows |
| La política CSP es un middleware propio | Django 5.2 no la incluye y la política es fija; no justifica otra dependencia |


## Decisiones de la fase 4a

| Decisión | Motivo |
|---|---|
| Permisos propios en lugar de los de Django | La matriz es por acción de negocio, no por tabla. Las tablas de grupos y permisos de Django existen porque axes las necesita, pero no se usan |
| Un rol por usuario | Es lo que define la matriz aprobada y evita combinaciones que rompan la separación de funciones |
| Código de un solo uso en lugar de enlace | No deja secretos en direcciones web ni registros |
| Las pruebas usan la cuenta limitada `inventario_app` | Detectan permisos de base de datos que faltan o sobran |
| `pytest-xdist` | Reparte las pruebas entre procesos; Argon2 las hace lentas a propósito |

## Decisiones de la fase 4b

| Decisión | Motivo |
|---|---|
| El precio cambia mediante su propia operación y permiso | Editar un producto no permite alterar su precio, ni siquiera añadiendo campos a la solicitud |
| Crear un producto exige también `prices.update` | Crear implica fijar el primer precio |
| El historial de precios es de solo inserción | Permite explicar cualquier importe pasado |
| Un producto inactivo responde 404 a quien no puede verlo | No se revela que existe |
| Una categoría con productos activos no se puede desactivar | Evita productos en venta sin una categoría visible |
| Se retiró `django-environ` | Interpretaba los valores que empiezan por `$` como referencias a otras variables, y una contraseña así habría aparecido en el mensaje de error. Lo sustituye `config/env.py` |

## Decisiones de la fase 4c

| Decisión | Motivo |
|---|---|
| El saldo se guarda aparte y cambia en la misma transacción que su movimiento | Bloquear una sola fila por producto evita vender o retirar de más. `check_stock` comprueba que ambos cuadren |
| Toda operación bloquea primero el saldo | Un orden único evita interbloqueos |
| Un ajuste aplica la diferencia, no el total contado | Respeta los movimientos registrados entre el conteo y la aprobación |
| Un solo ajuste pendiente por producto | Dos conteos del mismo faltante lo descontarían dos veces |
| La base de datos también rechaza que alguien resuelva su propio ajuste | La separación de funciones no depende solo del código |
| Cada formulario de movimiento lleva una clave única | Un doble clic o un reenvío no repite el movimiento |
| Un producto inactivo admite salidas y ajustes, pero no entradas | Permite agotar o corregir lo que quedaba |
| El mínimo se cambia con `catalog.update` | Es un dato del producto, no un movimiento |
| El cajero ve las existencias, pero no los mínimos ni las alertas | Es lo que necesita para vender |

## Decisiones de la fase 4d

| Decisión | Motivo |
|---|---|
| Descuento, impuesto y redondeo se calculan por línea, y el total es su suma | Lo que se ve en cada línea siempre cuadra con el total. El impuesto se aplica después del descuento y la mitad se redondea hacia arriba |
| El formulario devuelve el total que vio quien cobra | Solo se compara: si un precio cambió entretanto, la venta se detiene y muestra el nuevo importe. Nunca se guarda |
| La venta se prepara sin JavaScript; el servidor recalcula en cada envío | Una sola versión del cálculo y ninguna excepción en la CSP |
| Pulsar Intro añade o recalcula, pero nunca registra | Los lectores de códigos suelen enviar Intro |
| El reenvío se reconoce comparando líneas y descuento | Es más simple que guardar una huella e igual de estricto |
| Ventas, líneas y anulaciones son de solo inserción | Anular añade un registro; la venta original no cambia |
| El descuento máximo se guarda en cada rol y lo edita el Administrador | Es configurable sin desplegar y el cambio queda auditado |
| Los números de venta pueden tener saltos | Los asigna una secuencia: evitar los saltos obligaría a registrar las ventas de una en una. No son números de factura |
| Hypothesis, solo en desarrollo | Prueba el cálculo con miles de combinaciones; estaba previsto en la estrategia |

## Decisiones de la fase 4e

| Decisión | Motivo |
|---|---|
| Todos los reportes y la auditoría comparten un solo mecanismo | Permisos, periodo máximo, tiempo límite y registro de exportaciones se aplican en un único lugar |
| Periodo obligatorio, de 366 días como máximo y 30 por defecto | Ninguna consulta recorre todo el historial |
| Cada consulta se cancela a los 5 segundos | Un reporte no puede detener las cajas |
| Exportación de hasta 50 000 filas | Evita agotar la memoria. Se rechaza en lugar de recortarse, para que nadie trabaje con datos incompletos sin saberlo |
| Nginx limita reportes y auditoría a 60 consultas por minuto e IP, con ráfaga de 20 | El resto de la aplicación no se ve afectado |
| Las ventas anuladas no suman y se muestran aparte, en la fecha de la venta | El total coincide con lo vendido de verdad. Anular una venta antigua cambia el reporte de su periodo |
| CSV con punto y coma, coma decimal y marca UTF-8 | Es lo que abre bien un Excel en español |
| Los reportes respetan lo que cada persona puede ver | Un permiso mal concedido no descubre ventas ajenas ni productos inactivos |
| Catálogo cerrado de acciones de auditoría | Una acción mal escrita falla en las pruebas en vez de perderse entre los registros |

## Decisiones de las fases 5 y 6

| Decisión | Motivo |
|---|---|
| Tres reportes simultáneos como máximo entre todos los usuarios; el resto recibe 429 | Reservar capacidad para las ventas. Con cuatro hilos por proceso, siempre queda uno libre |
| La sesión se cierra tras cinco contraseñas actuales erróneas | No bloquea la cuenta: nadie puede dejar sin acceso a otra persona por esa vía |
| Aviso de fallos en la portada del Administrador, no por correo | El sistema no envía correo |
| Playwright para Python, solo en desarrollo | Las pruebas de navegador comparten datos y ejecución con las demás |
| Respaldo mediante un script dentro del contenedor `db`, no un servicio `backup` | `pg_dump` y `gpg` ya están en esa imagen; evita otro servicio y otra copia de las credenciales |
| Cifrado simétrico con GnuPG (AES-256) | Detecta alteraciones, a diferencia de `openssl enc` |
| Solo se restaura en una base vacía | Una restauración nunca sobrescribe datos existentes |
| Se publican las mismas imágenes que se analizaron | Reconstruirlas podría dar un resultado distinto |
| Dependabot no gestiona Python | No sabe regenerar el bloqueo con hashes; pip-audit revisa las dependencias cada semana |

## Decisiones del módulo de clientes

| Decisión | Motivo |
|---|---|
| Se añaden clientes y tarjetas, que el diseño inicial excluía | Lo pidió la persona responsable. Son cinco registros ficticios; el personal solo puede consultarlos |
| Todos los datos de la tarjeta se cifran con AES-256-GCM, y también cédula, teléfono, dirección y número de transferencia | Quien copie la base o un respaldo no puede leerlos sin la clave |
| La clave está en `FIELD_ENCRYPTION_KEY` y solo la recibe `web` | Datos y clave nunca están en el mismo lugar |
| El CVV no se guarda y la pantalla muestra solo los cuatro últimos dígitos | Es lo que exige PCI DSS; el número completo no se descifra para mostrarlo |
| Solo el Administrador consulta clientes, y cada consulta se audita | Mínimo privilegio y trazabilidad |
| El número de transferencia pertenece a la venta, es opcional y se escribe al registrarla | Identifica un pago, no a una persona. Lo ve quien puede ver la venta |

## Decisiones del portal de clientes

| Decisión | Motivo |
|---|---|
| Los clientes usan el mismo inicio de sesión que el personal | Un solo punto que proteger, con el mismo bloqueo, contraseñas y sesiones |
| El rol Cliente es fijo, con un único permiso, y ninguna cuenta puede entrar o salir de él | Un error de configuración no puede dar a un cliente acceso interno |
| Las páginas parten de la cuenta que inició sesión y no reciben el identificador del cliente | No hay un ID de cliente que se pueda cambiar por otro |
| El portal es solo de consulta, con la cédula y la tarjeta enmascaradas | Limita lo que obtiene quien robe una sesión |
| El Administrador crea la cuenta y entrega un código de un solo uso | Nadie más conoce la contraseña y no hay registro público |
| Quien cobra escribe el usuario del cliente al registrar la venta | La venta se vincula sin mostrarle los datos del cliente |
| La cuenta de la aplicación solo puede modificar el vínculo del cliente con su cuenta | Mínimo privilegio en la base de datos |

## Decisiones de la interfaz

| Decisión | Motivo |
|---|---|
| Menú lateral en escritorio y franja deslizante en móvil | Con doce secciones, el menú superior ocupaba dos líneas |
| Iconos dentro del HTML, sin bibliotecas ni JavaScript | La CSP no cambia y no hay dependencias nuevas |
| La portada muestra las ventas de hoy según lo que cada persona puede ver | El cajero solo ve las suyas |
