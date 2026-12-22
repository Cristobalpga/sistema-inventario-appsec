# Política de seguridad

## Cómo reportar una vulnerabilidad

No abras un issue público. Usa **Security → Report a vulnerability** en el repositorio de GitHub.

> Pendiente: quien mantenga el repositorio debe activar *Private vulnerability reporting* al publicarlo.

Incluye el componente, los pasos para reproducir el problema, el impacto y la versión. No envíes datos personales, credenciales ni secretos reales.

## Qué esperar

Objetivos de respuesta, sujetos a la disponibilidad de quien mantiene el proyecto:

| Paso | Plazo |
|---|---|
| Acuse de recibo | 3 días hábiles |
| Evaluación inicial | 7 días hábiles |
| Corrección crítica o alta | 30 días |

La corrección incluye una prueba de regresión. Pedimos no divulgar el problema hasta que esté disponible.

## Alcance

- **Incluido:** código, imágenes, configuración de Compose y pipeline de este repositorio.
- **Excluido:** denegación de servicio por volumen, ingeniería social y sistemas de terceros.

Prueba solo en instalaciones propias. Solo recibe correcciones la última versión de `main`.

## Estado

El proyecto no ha pasado una auditoría independiente. Consulta la [revisión OWASP](docs/security/owasp-top10-2025.md), los [riesgos residuales](docs/security/riesgos-residuales.md) y los [resultados de pruebas](docs/testing/resultados.md).
