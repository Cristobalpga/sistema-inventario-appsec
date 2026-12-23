# 03. Controles de seguridad

Cada control enlaza al código que lo aplica. Los enlaces son **permanentes**: apuntan a la versión [`7747c37`](https://github.com/Cristobalpga/sistema-inventario-appsec/commit/7747c37daab275cdd00980bcb21f7acdc3fa4b92) y no cambian aunque el código evolucione.

Documentos relacionados: [modelo de amenazas](01-modelo-de-amenazas.md) y [análisis de vulnerabilidades](02-analisis-de-vulnerabilidades.md).

| Control exigido | Estado | Amenazas que trata |
|---|---|---|
| [Contraseñas con Argon2id](#1-contraseñas-con-argon2id) | Implementado | A01 |
| [Sesiones seguras](#2-sesiones-seguras) | Implementado | A02, A25 |
| [Acceso por rol y por objeto](#3-control-de-acceso-por-rol-y-por-objeto) | Implementado | A10, A11, A12, A20, A21, A26 |
| [Validación y consultas parametrizadas](#4-validación-y-consultas-parametrizadas) | Implementado | A04, A07, A08, A17 |
| [CSRF](#5-csrf) | Implementado | A03 |
| [Límite de intentos](#6-límite-de-intentos) | Implementado | A01, A15, A16, A24 |
| [Errores sin detalles](#7-errores-sin-detalles) | Implementado | A13 |
| [Secretos en variables de entorno](#8-secretos-en-variables-de-entorno) | Implementado | A19 |
| [Uso de IA declarado](#9-uso-de-ia-declarado) | Declarado; revisión cruzada registrada | — |

## 1. Contraseñas con Argon2id

La base solo guarda el resultado de Argon2id, con una sal distinta por contraseña. Se usan los parámetros de Django 5.2: 100 MiB de memoria, 2 iteraciones y 8 hilos.

| Control | Código |
|---|---|
| Argon2id como único algoritmo | [`PASSWORD_HASHERS`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/config/settings/base.py#L89) |
| 12 caracteres como mínimo; se rechazan las comunes, las numéricas y las parecidas al usuario | [`AUTH_PASSWORD_VALIDATORS`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/config/settings/base.py#L90-L100) |
| Si un Administrador crea la cuenta, la persona fija su contraseña con un código de un solo uso; nadie más la conoce | [`_issue_code`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/accounts/services.py#L60-L70) |
| Del código solo se guarda su huella | [`_digest`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/accounts/services.py#L24-L26) |

**Pruebas:** [`test_password_is_stored_with_argon2id`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_sessions.py#L26-L29) · [`test_unknown_account_costs_the_same_hash`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_sessions.py#L80-L85) · [`test_code_stops_working`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_sessions.py#L176-L192).

## 2. Sesiones seguras

| Control | Código |
|---|---|
| La sesión se guarda en el servidor; el navegador solo tiene un identificador | [`SessionStore`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/accounts/session_store.py#L7-L17) |
| Caduca a los 15 minutos sin uso y a las 10 horas en total | [Duración](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/config/settings/base.py#L119-L126) y [`SessionLifetimeMiddleware`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/accounts/middleware.py#L16-L35) |
| Cookie `HttpOnly` y `SameSite=Strict` | [Atributos](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/config/settings/base.py#L125-L126) |
| Cookie `Secure` con prefijo `__Host-` | [Producción](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/config/settings/prod.py#L24-L25) |
| El identificador cambia al entrar, y solo hay una sesión por cuenta | [`_start_session`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/accounts/views.py#L81-L94) |
| Al salir, la sesión se elimina en el servidor | [`logout_view`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/accounts/views.py#L97-L102) |
| Cambiar la contraseña, el rol o el estado cierra las sesiones | [`revoke_sessions`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/accounts/services.py#L51-L52) |

**Pruebas:** [`test_session_id_changes_on_login`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_sessions.py#L88-L97) · [`test_session_cookie_attributes`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_sessions.py#L100-L104) · [`test_sec_02_stolen_cookie_is_useless_after_logout`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_sessions.py#L107-L113) · [`test_sec_02_idle_expiry`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_sessions.py#L116-L121) · [`test_sec_19_a_new_login_closes_the_previous_session`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_sessions.py#L230-L241).

## 3. Control de acceso por rol y por objeto

### Por rol

Todo está cerrado por defecto: una ruta que no declara su permiso no se abre, ni siquiera para el Administrador.

| Control | Código |
|---|---|
| Un único punto comprueba cada ruta | [`AccessMiddleware`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/accounts/middleware.py#L38-L83) |
| Cada vista declara el permiso que exige | [`requires`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/accounts/access.py#L23-L26) |
| El servicio vuelve a comprobarlo antes de actuar | [`authorize`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/accounts/access.py#L29-L32) |
| Catálogo cerrado; hay permisos que nunca se delegan | [`permissions.py`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/accounts/permissions.py#L6-L20) |

### Por objeto

Tener el permiso no basta: también se comprueba de quién es el dato. Lo ajeno responde 404, igual que si no existiera.

| Control | Código |
|---|---|
| El Cajero solo alcanza sus propias ventas | [`visible_sales`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/sales/services.py#L29-L33) y [`_sale`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/sales/views.py#L119-L126) |
| El cliente solo alcanza sus propias compras | [`_purchases`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/portal/views.py#L38-L39) y [`purchase_detail`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/portal/views.py#L88-L93) |
| El cliente solo alcanza sus propias tarjetas | [`_own_card`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/portal/views.py#L148-L150) y [`_own_cards`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/customers/services.py#L93-L97) |
| Nadie anula su propia venta | [`void_sale`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/sales/services.py#L171-L195) |
| Nadie aprueba su propio ajuste | [`_decide`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/inventory/services.py#L139-L152) |

**Pruebas:** [`test_every_route_declares_its_access`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_access.py#L77-L81) · [`test_role_by_route`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_access.py#L84-L112) · [`test_undeclared_view_is_closed_even_for_admin`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_access.py#L115-L125) · [`test_sec_09_cashier_cannot_reach_other_sales`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_sales.py#L85-L96) · [`test_sec_16_customer_only_sees_own_purchases_and_data`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_portal.py#L23-L53) · [`test_sec_20_other_customers_cards_are_out_of_reach`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_portal.py#L340-L353).

## 4. Validación y consultas parametrizadas

### Validación en el servidor

| Control | Código |
|---|---|
| Tipos, longitudes y opciones cerradas en cada formulario | [`SaleForm`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/sales/forms.py#L42-L95) |
| Cantidades e identificadores comprobados uno por uno | [`read_quantities`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/sales/forms.py#L21-L39) |
| Precios y totales calculados en el servidor; el total del navegador nunca se guarda | [`register_sale`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/sales/services.py#L77-L168) |
| El descuento no supera el máximo del rol | [`_validate`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/sales/services.py#L48-L58) |

### Consultas

La aplicación consulta con el ORM de Django, que envía los valores separados del SQL. Al atender solicitudes solo hay dos consultas escritas a mano, y ninguna incluye datos de usuarios.

| Control | Código |
|---|---|
| Filtros de ventas mediante el ORM | [`sale_list`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/sales/views.py#L22-L46) |
| Agrupación y orden de reportes elegidos entre opciones fijas | [`SalesForm`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/reports/forms.py#L62-L72) y [`TopProductsForm`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/reports/forms.py#L75-L81) |
| SQL manual con parámetro (`%s`) | [Tiempo límite de reportes](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/reports/views.py#L53) |
| SQL manual sin datos externos | [Comprobación de salud](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/core/views.py#L65) |
| La cuenta de la aplicación no es propietaria de la base | [`01_roles.sql`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/database/init/01_roles.sql#L7-L18) |

### Salida

Las plantillas escapan el contenido por defecto y ninguna lo desactiva. Además, la [política de contenido (CSP)](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/core/middleware.py#L13-L23) impide ejecutar scripts escritos en la página.

**Pruebas:** [`test_sec_05_filters_do_not_inject`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_reports.py#L50-L63) · [`test_sec_04_altered_total_is_rejected`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_sales.py#L30-L35) · [`test_sec_04_extra_amounts_are_ignored`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_sales.py#L38-L56) · [`test_sec_06_stored_markup_is_escaped`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_catalog.py#L17-L36).

## 5. CSRF

| Control | Código |
|---|---|
| Django exige un token en cada solicitud que cambia datos; ninguna vista está exenta | [`CsrfViewMiddleware`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/config/settings/base.py#L42) |
| Cada formulario incluye su token | [Ejemplo: inicio de sesión](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/frontend/templates/accounts/login.html#L9) |
| La cookie del token es `HttpOnly` y `SameSite=Strict` | [Atributos](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/config/settings/base.py#L154-L155) |
| También es `Secure`, con prefijo `__Host-` | [Producción](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/config/settings/prod.py#L26-L27) |
| Los cambios de estado no se aceptan por GET | [Ejemplo: `require_POST`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/accounts/views.py#L98-L99) |

**Pruebas:** [`test_sec_03_post_without_token`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_sessions.py#L149-L153) · [`test_sec_03_state_changes_reject_get`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_sessions.py#L156-L159) · [`test_post_without_csrf_token_is_rejected`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_http.py#L53-L57).

## 6. Límite de intentos

| Control | Código |
|---|---|
| Bloqueo de 15 minutos tras 5 fallos, por usuario e IP | [django-axes](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/config/settings/base.py#L106-L112) |
| 10 envíos por minuto e IP en acceso, registro y cambios con contraseña | [Nginx, zona `auth`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/deploy/nginx/default.conf#L3-L9) |
| La sesión se cierra tras 5 contraseñas actuales erróneas | [`confirm_password`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/accounts/confirmation.py#L9-L25) |
| 10 intentos de registro por hora e IP | [`_too_many_registrations`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/portal/views.py#L42-L49) |
| 60 reportes por minuto e IP, y 3 a la vez entre todos | [Nginx, reportes](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/deploy/nginx/default.conf#L11-L25) |

**Pruebas:** [`test_sec_01_lockout_after_five_failures`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_sessions.py#L32-L36) · [`test_sec_01_lockout_cannot_be_evaded`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_sessions.py#L39-L44) · [`test_sec_13_lockout_does_not_reach_other_addresses`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_sessions.py#L56-L60) · [`test_guessing_the_current_password_closes_the_session`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_sessions.py#L218-L227) · [`test_registration_is_limited_and_never_takes_an_account`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_portal.py#L216-L222).

## 7. Errores sin detalles

La persona ve un mensaje general. El detalle técnico queda en los registros del servidor, unido a la solicitud por un identificador.

| Control | Código |
|---|---|
| Modo de depuración desactivado | [`DEBUG = False`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/config/settings/base.py#L15) |
| Páginas de error propias, sin datos internos | [`500.html`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/frontend/templates/500.html), [`404.html`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/frontend/templates/404.html) y [`403.html`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/frontend/templates/403.html) |
| Un solo mensaje si la cuenta no existe, está inactiva o bloqueada, o la contraseña es errónea | [`LOGIN_ERROR`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/accounts/views.py#L35-L38) |
| Una base de datos ocupada responde 503 sin explicar la causa interna | [`DatabaseBusyMiddleware`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/core/middleware.py#L64-L84) |
| Identificador de cada solicitud, para localizar el error | [`RequestContextMiddleware`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/core/middleware.py#L28-L47) y [`JsonFormatter`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/core/logging.py#L8-L21) |
| Nginx no muestra su versión | [`server_tokens off`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/deploy/nginx/default.conf#L26) |

**Pruebas:** [`test_errors_do_not_reveal_internals`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_http.py#L43-L50) · [`test_sec_11_login_does_not_reveal_accounts`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_sessions.py#L63-L77) · [`test_ready_reports_failure_without_details`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/integration/test_database.py#L13-L20) · [`test_secrets_are_read_literally_and_never_shown`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_configuration.py#L61-L67).

## 8. Secretos en variables de entorno

Ningún secreto está en el código, en las imágenes ni en el repositorio. Cada instalación genera los suyos.

| Control | Código |
|---|---|
| Los valores se leen del entorno y no aparecen en los errores | [`env.text`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/config/env.py#L8-L12) |
| La aplicación no arranca con claves ausentes, cortas o de ejemplo | [Comprobaciones de `prod.py`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/config/settings/prod.py#L12-L17) |
| Compose exige cada variable | [`docker-compose.yml`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/docker-compose.yml#L31-L35) |
| Los secretos se generan al azar en cada equipo | [`render`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/deploy/scripts/init_env.py#L15-L21) |
| La plantilla no contiene valores reales | [`.env.example`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/.env.example) |
| `.env` queda fuera del repositorio | [`.gitignore`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/.gitignore#L1-L7) |
| Los datos de clientes se cifran con una clave que no está en la base | [`EncryptedTextField`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/apps/core/encryption.py#L39-L61) |
| Gitleaks revisa todo el historial en cada ejecución | [Etapa del pipeline](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/.github/workflows/pipeline.yml#L93-L99) |

**Pruebas:** [`test_no_credentials_in_the_code`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_configuration.py#L97-L108) · [`test_production_requires_each_variable`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_configuration.py#L40-L44) · [`test_production_rejects_unsafe_values`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_configuration.py#L56-L58) · [`test_generated_env_has_distinct_secrets_and_no_placeholders`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/unit/test_core.py#L30-L35) · [`test_sec_15_sensitive_data_is_encrypted_at_rest`](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/tests/security/test_sales.py#L198-L235).

## 9. Uso de IA declarado

El uso de inteligencia artificial está declarado en [`USO_DE_IA.md`](../USO_DE_IA.md), con la herramienta, las tareas, ejemplos de instrucciones y los errores que se corrigieron. [Versión permanente](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/USO_DE_IA.md).

**Pendiente:** la sección [«Revisión y validación humana»](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/USO_DE_IA.md#L41-L44) debe completarla la persona que revise el código, con fecha, alcance y resultado.

## Límites de estos controles

Reducen el riesgo, pero no lo eliminan. No hay segundo factor de autenticación ni gestor externo de secretos, y nadie ajeno al proyecto lo ha auditado. Consulta los [riesgos residuales](security/riesgos-residuales.md).

## 10. Controles adicionales de operación

La versión de cierre agrega /health con respuesta mínima y prueba de conectividad, registro operativo de intentos fallidos y monitoreo externo. **Versión desplegada y validada el 23 de diciembre de 2026.** Referencias a la implementación:

- [URL y vista health](../backend/config/urls.py), [ready](../backend/apps/core/views.py), [prueba](../tests/integration/test_database.py).
- [Registro de fallo y bloqueo](../backend/apps/accounts/views.py), [formato JSON](../backend/apps/core/logging.py).
- [Configuración Render](../backend/config/settings/render.py), [workflow de monitoreo](../.github/workflows/monitoreo.yml).

No se desactiva el control de rol, Axes, CSRF, las sesiones seguras ni el Quality Gate.


## 11. Validación operativa y revisión cruzada

- [PR #4 aprobado](https://github.com/Cristobalpga/sistema-inventario-appsec/pull/4).
- [PR #5 integrado](https://github.com/Cristobalpga/sistema-inventario-appsec/pull/5).
- [Configuración Render](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/2dd6f4cbfec5b64d8aaaa632a657d5b8e46d0488/backend/config/settings/render.py).
- [Control de monitoreo](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/2dd6f4cbfec5b64d8aaaa632a657d5b8e46d0488/.github/workflows/monitoreo.yml).
- [Validación de producción](evidencias/validacion-produccion.md).

Se validaron las cabeceras HTTPS, los permisos mínimos de la
base de datos y el bloqueo por cinco intentos fallidos.
La revisión cruzada no equivale a una auditoría independiente.
