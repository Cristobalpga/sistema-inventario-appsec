# Estrategia de pruebas y CI/CD

Diseño aprobado el 2026-12-22.

| Nivel | Contenido | Herramienta |
|---|---|---|
| Unitarias | Cálculo, redondeo, descuentos y reglas | pytest, Hypothesis |
| Integración | Transacciones, concurrencia, idempotencia y restricciones | pytest-django con PostgreSQL real |
| Seguridad | SEC-01 a SEC-20 y matriz rol × ruta completa | pytest |
| Navegador | Flujo principal por rol y prueba de XSS | Playwright |
| Operación | Instalación limpia, respaldo y restauración | Scripts y Compose |

- **Cobertura:** 85 % global y 95 % de ramas en ventas, inventario y permisos.
- **OWASP:** uso el [Top 10:2025](https://owasp.org/Top10/2025/), con evidencia, fecha y resultado por categoría.
- **Regresión:** cada vulnerabilidad corregida deja una prueba.

## CI/CD

Definido en [`pipeline.yml`](../../.github/workflows/pipeline.yml).

| Etapa | Herramienta | Bloquea si |
|---|---|---|
| Calidad | Ruff | Hay errores |
| Pruebas | pytest y coverage | Falla una prueba o baja la cobertura |
| SAST | SonarQube, con el informe de Bandit | No supera el umbral, o queda algún error, vulnerabilidad o punto de seguridad en todo el código |
| Secretos | Gitleaks | Detecta un secreto |
| Dependencias | pip-audit | Hay una vulnerabilidad conocida sin excepción aprobada |
| Imagen y SBOM | Trivy | Hay vulnerabilidades críticas o altas con corrección, o un secreto dentro de una imagen |
| DAST | OWASP ZAP sobre Compose temporal | Hay alertas altas |
| Publicación | GHCR | Falla cualquier etapa o lo publicado no coincide con lo analizado; solo desde `main` protegida o etiquetas |

- Permisos `contents: read` por defecto y `packages: write` solo al publicar.
- Actions fijadas a SHA completo y actualizadas con Dependabot.
- Toda excepción lleva motivo, responsable y vencimiento.
- **No recomiendo SonarQube ahora:** repite parte de estos controles y agrega otro servicio.
