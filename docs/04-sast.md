# 04. Análisis estático (SAST)

## Alcance y evidencia verificable

- Proyecto: [SonarQube Cloud](https://sonarcloud.io/summary/overall?id=Cristobalpga_sistema-inventario-appsec).
- Ejecución [Pipeline #12](https://github.com/Cristobalpga/sistema-inventario-appsec/actions/runs/51022846690) de main, commit [e000c05](https://github.com/Cristobalpga/sistema-inventario-appsec/commit/e000c055a5c00bca3de6c604af1a027adbf317c4), 22 de diciembre de 2026: GitHub muestra Success y el job [SAST con SonarQube Cloud](https://github.com/Cristobalpga/sistema-inventario-appsec/actions/runs/51022846690/job/157528704001) completado correctamente. El job Publicar también terminó.
- El informe del equipo consigna 0 vulnerabilidades, 0 errores, 0 puntos pendientes y 97 % de cobertura; la revisión directa del panel y sus estados individuales queda a cargo del equipo. Un pipeline verde no sustituye la revisión humana de cada hotspot.
- Los análisis incluyen Bandit y SonarQube; el bloqueo se implementa en `deploy/scripts/sonar_gate.py`.

## Hallazgos corregidos

Los siguientes cuatro casos derivan de los hallazgos V-05 a V-08 registrados en [02](02-analisis-de-vulnerabilidades.md). El **antes** se describe a partir del informe original; no se inventa código histórico. El **después** se verificó en el ZIP de main y se enlaza al commit documentado.

| Hallazgo / CWE | Antes | Después (código) | Impacto reducido |
|---|---|---|---|
| V-05 / CWE-829 | Instalación permitía distribuciones fuente y ejecución durante el build | [Dockerfile](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/backend/Dockerfile#L11-L12): wheels y hash obligatorio, sin dependencias transitivas no controladas | Reduce ejecución inesperada durante instalación; no elimina el riesgo de un wheel comprometido |
| V-06 / CWE-732 | Directorio de informes podía escribirse por usuarios ajenos | [pipeline](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/.github/workflows/pipeline.yml#L164-L165): directorio dedicado, propietario 1000 y modo 755 | Reduce manipulación de reportes por terceros |
| V-07 / CWE-88 | Argumentos pasados al comando interno de bloqueo | [lock.py](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/deploy/scripts/lock.py#L17-L35): solo acepta la opción prevista, argumento construido como lista | Reduce inyección de argumentos imprevistos |
| V-08 / CWE-22 | Se aceptaba una ruta de informe arbitraria | [sonar_gate.py](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/deploy/scripts/sonar_gate.py#L64): ruta fija | Evita lectura arbitraria por argumento |

Para cerrar el requisito exacto, adjuntar al menos tres capturas o permalinks de los diffs de las revisiones que corrigieron los hallazgos, con regla, archivo, línea, severidad del analizador y nueva ejecución. [PR #1](https://github.com/Cristobalpga/sistema-inventario-appsec/pull/1) reúne el trabajo del pipeline; confirmar los commits específicos antes de entregar.

## Triage de hotspots y exclusiones

| Regla de la configuración | Justificación documentada | Revisión humana requerida |
|---|---|---|
| S2068 (3 avisos) | Etiquetas de acciones de auditoría contienen «password», no valores de contraseña | Confirmar cada línea y cambiar a False positive/Safe según corresponda en la UI |
| S5443 | Uso de /dev/shm en contenedor para Gunicorn | Confirmar aislamiento y permisos |
| S4830 / S5527 | Verificación TLS deshabilitada en smoke.py por certificado autofirmado local | La propuesta añade validación de origen loopback y restringe redirecciones al mismo origen; nunca usar para Render. Revisar cada regla. |

Las exclusiones actuales se encuentran en [sonar-project.properties](https://github.com/Cristobalpga/sistema-inventario-appsec/blob/7747c37daab275cdd00980bcb21f7acdc3fa4b92/sonar-project.properties#L19-L31). Una exclusión por regla/archivo puede ocultar hallazgos futuros en ese archivo; no debe considerarse equivalente a una revisión individual. Preferir decisiones trazables de la UI con comentarios, retirar exclusiones solo cuando se haya confirmado la clasificación de cada alerta y repetir SAST. No quitar reglas para forzar un gate verde.

**Pendientes de evidencia:** captura Quality Gate, pestaña Security Hotspots con 100 % revisado y estados Safe/Fixed justificados (o ningún hotspot), tres diffs de antes/después y enlace al análisis de la versión finalmente desplegada.

Fuente: [SonarQube Cloud — Reviewing security hotspots](https://docs.sonarsource.com/sonarqube-cloud/managing-your-projects/issues/reviewing-security-hotspots).
