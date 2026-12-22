# Uso de inteligencia artificial

Última actualización: 2026-12-22 (fase 3).

## Herramientas y tareas

| Herramienta | Tareas |
|---|---|
| Claude Code (Anthropic) | Análisis, diseño, modelo de amenazas, código, pruebas, configuración y documentación |

Hasta ahora, todo el contenido del repositorio fue generado con esta herramienta a partir de los requisitos de la persona responsable del proyecto.

## Prompts representativos

Fragmentos literales:

1. «Antes de implementar, analiza los requisitos y presenta una propuesta técnica. No empieces a programar en la primera respuesta.»
2. «Elabora una matriz STRIDE con al menos 12 amenazas concretas, relacionadas con los componentes y flujos reales de esta aplicación.»
3. «Aprobar diseño»

## Contenido generado que se corrigió

Estas correcciones las hizo la propia herramienta al revisar o probar su trabajo.

| Contenido | Problema | Cambio | Motivo |
|---|---|---|---|
| Modelo entidad-relación | No representaba la aprobación de ajustes exigida por la matriz RBAC | Se añadió `ADJUSTMENT_REQUEST` y sus relaciones | Sin esa entidad no se puede impedir que alguien apruebe su propio ajuste |
| Servicio `dev-certs` de Compose | Usaba la imagen `web`, cuyo usuario no podía escribir en el volumen de certificados | Pasó a usar la imagen `proxy`, con un directorio del propietario correcto | Mantener el contenedor sin privilegios |
| Configuración de Ruff | No reconocía `backend/` como código propio y ordenaba mal las importaciones | Se declaró la ruta en `pyproject.toml` | Un aviso falso habitual acaba por ignorarse |

## Revisión y validación humana

- La persona responsable aprobó el diseño el 2026-12-22, con sus valores por defecto y sin MFA.
- **Pendiente:** revisión humana del código. Debe completarla quien la realice, con fecha, alcance y resultado.
