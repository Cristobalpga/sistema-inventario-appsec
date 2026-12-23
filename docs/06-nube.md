# 06. Despliegue seguro en la nube

**Estado:** aplicación desplegada y operativa en Render.

## Arquitectura de despliegue

Navegador → HTTPS y TLS administrados por Render → servicio web basado en imagen GHCR `web@sha256:...` (Gunicorn/Django y WhiteNoise para los archivos estáticos) → PostgreSQL administrado en la misma región por conexión interna. Mantener un usuario de aplicación restringido y un usuario propietario para las migraciones. Los datos de la demostración son exclusivamente ficticios.

El despliegue local usa Nginx y Compose; la variante Render usa una sola imagen web para el plan de demostración. No afirmar que los límites de Nginx están presentes en Render. Axes y los controles de aplicación permanecen; validar el comportamiento desde distintas IP y revisar reportes costosos. La configuración propuesta no acepta X-Forwarded-For sin verificar la cadena de proxy; podría agrupar clientes tras un proxy. La base usa TLS requerido; validar disponibilidad y, si procede, certificados para verify-full.

### DFD del despliegue

```mermaid
flowchart LR
  subgraph Internet["Zona no confiable"]
    U["Usuario / navegador"]
    M["GitHub Actions Monitoreo"]
  end
  subgraph Edge["Frontera de borde Render"]
    TLS["Terminación TLS / proxy administrado"]
  end
  subgraph App["Frontera de aplicación"]
    W["Gunicorn + Django + WhiteNoise (imagen aprobada)"]
    A["Eventos operativos y auditoría"]
  end
  subgraph Data["Frontera de datos"]
    D[("PostgreSQL administrado")]
    S[("Variables de entorno de Render")]
  end
  subgraph Delivery["Frontera de entrega"]
    CI["CI + aprobación production"]
    GH[("GHCR digest inmutable")]
  end
  U -->|"HTTPS"| TLS
  M -->|"HTTPS /health"| TLS
  TLS --> W
  W -->|"SQL/TLS y mínimo privilegio"| D
  S -->|"Secretos inyectados"| W
  W --> A
  CI -->|"Imagen escaneada"| GH
  GH -->|"Pull por digest"| W
```

## Matriz de responsabilidad compartida

| Capa | Render | Equipo |
|---|---|---|
| Infraestructura física y host | Seguridad física, hipervisor y operación del host | Elegir región, plan; identificar disponibilidad esperada |
| SO y runtime de imagen | Host y aislamiento de la plataforma | Imagen base, parches, dependencias, usuario no root, hardening de Dockerfile y Trivy |
| Red | Borde, red administrada, encaminamiento y controles de infraestructura | Exponer solo el servicio HTTPS; restringir acceso externo a BD; evitar bypass, analizar IP/proxy y límites |
| TLS | Certificado del dominio Render y terminación TLS | Exigir HTTPS, cookies Secure, HSTS tras verificar, proteger conexión a PostgreSQL |
| Imagen y suministro | Ejecutar la imagen indicada | Publicar digest exacto escaneado en GHCR, SBOM, aprobar antes de publicar y desplegar, verificar digest |
| Código y lógica | No corrige fallos de la aplicación | Autorización por objeto y rol, validación, CSRF, Argon2id, errores seguros, sesiones |
| Datos | Motor gestionado según el plan | Datos ficticios, cifrado, mínimos privilegios, retención, restauración y eliminación segura |
| Identidades | Autenticación y permisos del panel Render | Accesos de integrantes, roles de la app, MFA de cuentas de proveedor, revocación, separar owner y app |
| Secretos | Almacenamiento de variables de entorno conforme al servicio | Generación, acceso mínimo, rotación, no subir .env, tokens del entorno production |
| Disponibilidad y monitoreo | Health checks y operación de plataforma | /health, logs sin secretos, alertas, pruebas de incidente, plan de recuperación |
| Copias de seguridad | Según el plan contratado | Confirmar limitaciones del plan gratuito, exportación cifrada, restauración y custodiar clave |

## Criterios de cierre
- [ ] Servicio creado desde imagen GHCR (no rebuild desde rama), auto-deploy por otros medios desactivado.
- [x] URL pública en Render; GET /health 200 con JSON status ok.
- [ ] En Settings de Render: variables de entorno seguras, DEBUG=False, dominio exacto, base con rol de aplicación.
- [ ] Enlace del pipeline main tras aprobación de production; job desplegado termina correctamente.
- [ ] Captura del deploy live con digest/commit y evidencia de TLS y cabeceras, sin secretos.
- [ ] Retención de la URL hasta la nota. El plan gratuito puede suspenderse por inactividad y su base gratuita expira; revisar fecha de expiración, exportar y proteger datos ficticios.

Referencias: [Render — deploy prebuilt image](https://render.com/docs/deploying-an-image), [Django en Render](https://render.com/docs/deploy-django), [Health checks](https://render.com/docs/health-checks), [Free plan](https://render.com/docs/free).


## Resultados efectivos del despliegue

- [Servicio público](https://appsec-inventario.onrender.com).
- [Endpoint de salud](https://appsec-inventario.onrender.com/health).
- [Pipeline de producción](https://github.com/Cristobalpga/sistema-inventario-appsec/actions/runs/51274548797).
- PostgreSQL administrado con cuenta de aplicación restringida.
- TLS, cabeceras de seguridad y autenticación comprobados.
- [Evidencias técnicas](evidencias/validacion-produccion.md).

La variante Render utiliza la imagen web, no el proxy Nginx
del entorno local. No se atribuyen a Render los controles
que solo pertenecen a dicho proxy.

Quedan como acciones de seguimiento la comprobación del
digest exacto, la restricción del acceso externo a PostgreSQL,
la retención de respaldos y las limitaciones del plan.
