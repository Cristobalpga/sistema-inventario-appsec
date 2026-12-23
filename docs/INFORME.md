# Informe final — Sistema de inventario y ventas

Universidad Tecnológica de Panamá · Facultad de Ingeniería de Sistemas Computacionales  
Aplicaciones Seguras (postgrado) · Equipo APL-SEC-UTP · 23 de diciembre de 2026  
Docente: Juan Antonio Zamora Arosemena

## Resumen ejecutivo

Se desarrolló una aplicación modular web con Django, PostgreSQL y Docker para administrar inventario, ventas, clientes y reportes. Los cinco roles limitan la operación de cada cuenta; el sistema emplea datos exclusivamente ficticios. Las decisiones se derivan del modelo STRIDE y se vinculan con pruebas automatizadas.

## Decisiones principales

1. Monolito modular y transacciones atómicas, cálculo de precio en servidor, bloqueos de existencias, idempotencia y auditoría.
2. Argon2id, cierre real de sesión, cookies HttpOnly/Secure/SameSite, CSRF y bloqueo por cinco intentos durante quince minutos.
3. RBAC basado en el servidor y autorización por objeto, filtrado de ventas y compras propias; mínimo privilegio de PostgreSQL.
4. ORM, validación, cifrado AES-256-GCM de datos ficticios, respaldo cifrado y límites de operación.
5. CI/CD con GitHub Actions, Quality Gate, Gitleaks, pip-audit, Trivy, SBOM, pruebas y ZAP pasivo. Artefacto publicado por digest y proyecto de despliegue por aprobación.

## Evidencia y estado de los ocho checks

| Check | Evidencia | Estado |
|---|---|---|
| 1 | [Modelo STRIDE](01-modelo-de-amenazas.md) | Documentado |
| 2 | [Vulnerabilidades y CVSS](02-analisis-de-vulnerabilidades.md) | Documentado |
| 3 | [Controles](03-controles.md) y [IA](../USO_DE_IA.md) | Implementados y con revisión cruzada |
| 4 | [SAST](04-sast.md) | Pipeline exitoso; Quality Gate aprobado y 0 hotspots pendientes |
| 5 | [Pipeline de producción](https://github.com/Cristobalpga/sistema-inventario-appsec/actions/runs/51274548797) | Publicación y despliegue exitosos |
| 6 | [Nube](06-nube.md) | Render operativo |
| 7 | [Incidente](07-incidente.md) | Simulación, bloqueo, recuperación y alerta comprobados |
| 8 | Este informe | Pendiente cierre de presentación y entrega académica |

La validación local de la rama del PR #5 registró 421
pruebas aprobadas y 97.35% de cobertura global. Estos
resultados locales no deben confundirse con una medición
independiente sobre el servicio de producción.

[Validación de producción](evidencias/validacion-produccion.md).

## Riesgos residuales y acciones

| Riesgo | Acción siguiente |
|---|---|
| Ausencia de MFA y recuperación de cuenta insuficiente | Implementar MFA, recuperación verificada, probar revocación |
| Manejo de tarjetas aun ficticias; sin PCI DSS | Evitar datos de tarjetas reales, reducir almacenamiento a referencia y últimos cuatro dígitos |
| Sin firma de imágenes ni atestación | Añadir attestations/firma, verificar procedencia del digest |
| Auditoría manipulable por operador | Exportar registros cifrados a almacenamiento externo; política de acceso y retención |
| Límites del plan gratuito y cambios de proxy | Validar IP, límites de memoria/CPU, reportes, disponibilidad y backups antes de nota |
| Riesgo de dependencia y falso positivo | Revisar cada aviso, no excluir reglas para pasar; seguimiento de dependencias |
| Sin auditoría independiente ni DAST autenticado exhaustivo | Revisar código en equipo, prueba de penetración autorizada y regresión |

## Aprendizajes del uso de IA

La IA permitió acelerar el diseño, implementación, revisión y pruebas. El equipo sigue siendo responsable de comprender cada control, verificar paquetes, reconocer límites de análisis, revisar correcciones y validar el sistema. Clasificar una alerta no es equivalente a corregir una vulnerabilidad; un gate verde no es garantía de seguridad. La trazabilidad se conserva en USO_DE_IA.md.

## Aportes individuales

| Integrante | Aporte verificable | Evidencia |
|---|---|---|
| Cristobalpga | Desarrollo inicial, arquitectura, pipeline y revisión | [Historial](https://github.com/Cristobalpga/sistema-inventario-appsec/commits/main) |
| Utp-AE (Alcides Espinosa) | STRIDE, CVSS, revisión, despliegue seguro, pruebas, incidentes y monitoreo | [PR #4](https://github.com/Cristobalpga/sistema-inventario-appsec/pull/4), [PR #5](https://github.com/Cristobalpga/sistema-inventario-appsec/pull/5), [PR #12](https://github.com/Cristobalpga/sistema-inventario-appsec/pull/12) |
| magmcn | Documentación y evidencias SAST; evidencias del pipeline, SBOM, ruleset, Trivy, monitoreo y Dependabot | [PR #6](https://github.com/Cristobalpga/sistema-inventario-appsec/pull/6), [PR #14](https://github.com/Cristobalpga/sistema-inventario-appsec/pull/14), [PR #15](https://github.com/Cristobalpga/sistema-inventario-appsec/pull/15) |
| sthefanyg21 | Documentación de monitoreo y respuesta a incidentes | [PR #7](https://github.com/Cristobalpga/sistema-inventario-appsec/pull/7) |

Los aportes se describen a partir de la actividad registrada
en GitHub y deben ser ratificados por cada integrante.

## Demo y cierre

La entrega debe acreditar un cambio pequeño aprobado por otro integrante, checks verdes, publicación con aprobación production, despliegue del digest exacto y funcionamiento en HTTPS. Incluir enlace de presentación, URL y ejecución de monitoreo tras comprobarlas. No sustituir pruebas o revisiones pendientes por afirmaciones no verificadas.


## Conclusión operativa

El proyecto integra controles preventivos, detectivos y de
recuperación dentro de un proceso DevSecOps. El despliegue
en Render, el mínimo privilegio en PostgreSQL, el bloqueo
de autenticación y la recepción de alertas fueron probados.

- [Aplicación](https://appsec-inventario.onrender.com).
- [Pipeline](https://github.com/Cristobalpga/sistema-inventario-appsec/actions/runs/51274548797).
- [Monitoreo](https://github.com/Cristobalpga/sistema-inventario-appsec/actions/runs/51282923581).
- [Prueba de alerta](https://github.com/Cristobalpga/sistema-inventario-appsec/actions/runs/51283321190).

El éxito del pipeline no elimina el riesgo residual. Se
mantiene el seguimiento de vulnerabilidades sin parche
documentado en [Trivy](evidencias/trivy.md).

## Presentacion de la defensa

- [Presentacion final](Defensa_APL-SEC-UTP.pptx)
