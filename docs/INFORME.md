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

| Check | Evidencia | Estado al cierre de la auditoría del 23/12 |
|---|---|---|
| 1 | [Modelo STRIDE](01-modelo-de-amenazas.md) | 26 amenazas; incorporar criticidad e imagen |
| 2 | [Análisis](02-analisis-de-vulnerabilidades.md) | 10 hallazgos históricos; incorporar riesgos CVSS |
| 3 | [Controles](03-controles.md) y [IA](../USO_DE_IA.md) | Enlaces permanentes; revisión humana pendiente |
| 4 | [SAST](04-sast.md) | [Pipeline #12](https://github.com/Cristobalpga/sistema-inventario-appsec/actions/runs/51022846690) exitoso; confirmar panel y triage |
| 5 | [Pipeline #12](https://github.com/Cristobalpga/sistema-inventario-appsec/actions/runs/51022846690) | Publicación GHCR exitosa; revisión de PR, ruleset, CODEOWNERS y production pendientes |
| 6 | [Nube](06-nube.md) | Sin URL ni deploy real |
| 7 | [Incidente](07-incidente.md) | Sin ejecución del incidente/alerta ni monitoreo |
| 8 | Este informe | Presentación y aportes reales por completar |

Los 400 tests aprobados y 97 % de cobertura son resultados históricos reportados por el equipo; el run #12 fue verificado en GitHub, pero no se descargaron los logs ni se ejecutaron las pruebas nuevamente en esta auditoría. Los resultados se refieren a las versiones del 22 de diciembre. Los cambios posteriores deben analizarse y probarse nuevamente.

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

## Aportes individuales (completar con realidad, no atribuir automáticamente)

| Integrante | Aporte verificable | Commit, PR o evidencia |
|---|---|---|
| Cristóbal González (autor visible del repositorio) | Confirmar aportes y revisión personal | [Historial](https://github.com/Cristobalpga/sistema-inventario-appsec/commits/main) |
| Pendiente nombre | Pendiente describir actividad real | Pendiente |
| Pendiente nombre si aplica | Pendiente | Pendiente |
| Pendiente nombre si aplica | Pendiente | Pendiente |

## Demo y cierre

La entrega debe acreditar un cambio pequeño aprobado por otro integrante, checks verdes, publicación con aprobación production, despliegue del digest exacto y funcionamiento en HTTPS. Incluir enlace de presentación, URL y ejecución de monitoreo tras comprobarlas. No sustituir pruebas o revisiones pendientes por afirmaciones no verificadas.
