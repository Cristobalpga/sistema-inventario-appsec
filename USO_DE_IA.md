# Uso de inteligencia artificial

Última actualización: 2026-12-22 (fases 5 a 7).

## Herramientas y tareas

| Herramienta | Tareas |
|---|---|
| Claude Code (Anthropic) | Análisis, diseño, modelo de amenazas, código, pruebas, configuración y documentación |

Hasta ahora, todo el contenido del repositorio fue generado con esta herramienta a partir de los requisitos de la persona responsable del proyecto.

## Prompts representativos

Fragmentos literales:

1. «Antes de implementar, analiza los requisitos y presenta una propuesta técnica. No empieces a programar en la primera respuesta.»
2. «Elabora una matriz STRIDE con al menos 12 amenazas concretas, relacionadas con los componentes y flujos reales de esta aplicación.»
3. «Aprobar diseño» y «Comenzar fase 4a»
4. «Enfócate en terminar el proyecto sin realizar muchas pruebas ya que se esta haciendo tarde.»

## Contenido generado que se corrigió

Estas correcciones las hizo la propia herramienta al revisar o probar su trabajo.

| Contenido | Problema | Cambio | Motivo |
|---|---|---|---|
| Modelo entidad-relación | No representaba la aprobación de ajustes exigida por la matriz RBAC | Se añadió `ADJUSTMENT_REQUEST` y sus relaciones | Sin esa entidad no se puede impedir que alguien apruebe su propio ajuste |
| Servicio `dev-certs` de Compose | Usaba la imagen `web`, cuyo usuario no podía escribir en el volumen de certificados | Pasó a usar la imagen `proxy`, con un directorio del propietario correcto | Mantener el contenedor sin privilegios |
| Ficha de permisos de un rol | Las casillas aparecían vacías; guardar habría borrado los permisos del rol. Las pruebas pasaban y se detectó en una captura de pantalla | Se corrigió el tipo de dato y se añadió una prueba de regresión | Una prueba que solo envía el formulario no comprueba lo que ve la persona |
| Lectura de variables con `django-environ` | La biblioteca elegida trataba como referencia todo valor que empezara por `$`, y podía mostrar una contraseña en un error | Se sustituyó por un lector propio de pocas líneas, con prueba de regresión | La configuración debe leerse literalmente |
| Aprobación de ajustes | Bloqueaba el ajuste y después el saldo, al revés que la solicitud. Las primeras pruebas pasaban, pero ambas operaciones a la vez se bloqueaban entre sí | Todas las operaciones bloquean primero el saldo; se añadió una prueba que reproducía el fallo | Un orden único de bloqueo evita el interbloqueo |
| Líneas de una venta | Se guardaban en un orden arbitrario, distinto del que veía quien cobra. Las pruebas pasaban y se detectó en una captura de pantalla | Se conserva el orden del formulario; se añadió una prueba | El comprobante debe coincidir con lo que se cobró |
| `.gitignore` | La regla `reports/`, para informes generados, ocultaba también el módulo de reportes. Todo pasaba en el equipo de trabajo, pero faltaba en el commit | La regla se limitó a la raíz | Lo que cuenta es lo que hay en el repositorio; por eso se prueba desde un clon limpio |
| Reporte «Más vendidos» | Repetía la consulta más costosa para paginar. Funcionaba, pero con un año de datos rozaba el tiempo límite | Se lee una sola vez; se midió antes y después | Las pruebas con pocos datos no revelan problemas de rendimiento |
| Capacidad de los reportes | El límite por IP de la fase 4e parecía suficiente, pero 20 reportes a la vez hacían esperar 18 s a la caja | Límite de reportes simultáneos y más hilos; medido de nuevo en 0,1 s | La prueba anterior comprobó que las ventas respondían, no cuánto tardaban |
| Pipeline | Nunca se había ejecutado. Al probar sus pasos, el análisis de imágenes encontró vulnerabilidades reales y la publicación elegía mal el identificador de la imagen | Se corrigieron las imágenes y el paso, y se añadió un control negativo | Un control sin ejecutar no es una prueba |
| Cambio de contraseña | No anulaba los códigos de restablecimiento pendientes | Se anulan; prueba de regresión | Quien tuviera un código podía deshacer el cambio |
| Configuración de Ruff | No reconocía `backend/` como código propio y ordenaba mal las importaciones | Se declaró la ruta en `pyproject.toml` | Un aviso falso habitual acaba por ignorarse |

## Revisión y validación humana

- La persona responsable aprobó el diseño el 2026-12-22, con sus valores por defecto y sin MFA.
- **Pendiente:** revisión humana del código. Debe completarla quien la realice, con fecha, alcance y resultado.



## Asistencia adicional mediante ChatGPT

Se utilizó ChatGPT como herramienta de apoyo para revisar y complementar el modelo de amenazas, la clasificación de activos, la valoración de riesgos mediante CVSS y la documentación de los controles de seguridad. Las propuestas están sujetas a revisión y validación técnica por los integrantes del equipo.

## Validaciones técnicas adicionales

Se utilizó ChatGPT para apoyar la implementación de mejoras del pipeline CI/CD, monitoreo, despliegue seguro y documentación técnica.

El integrante Utp-AE ejecutó las pruebas locales de la aplicación, verificó la construcción de los contenedores y corrigió, con asistencia de IA, un problema de compatibilidad de rutas en Windows en el script de cobertura.

Se obtuvieron 414 pruebas aprobadas, una cobertura global de 96.92%, cobertura de ramas críticas del 100% y ocho smoke tests satisfactorios. La revisión cruzada de las modificaciones técnicas y el despliegue en Render permanecen pendientes.

## Asistencia adicional mediante Claude (Anthropic)

Se utilizó Claude, en modo chat, para redactar el borrador de `docs/04-sast.md` (check 4). Claude leyó los commits `f4bc4cc`, `d3cc362` y `3bdace2`, el archivo `sonar-project.properties` y el panel de SonarQube Cloud, y con eso armó la estructura del documento y los antes y después de cuatro hallazgos corregidos.

Prompt representativo: «Haz el 04-sast.md con los hallazgos corregidos, sin inventar datos, usando el código real de los commits».

Qué se corrigió de lo que generó la herramienta:
- Claude atribuyó primero las correcciones de SonarQube al commit `efdce8e`. Al revisar el commit se comprobó que solo cambia `sonar_gate.py`; las correcciones reales están en los otros commits y el documento se rehízo con ellos.

Verificación: Magdiel McNamee verificó el contenido del documento contra los commits en GitHub y contra el panel de SonarQube Cloud antes de subirlo.

## Validaciones posteriores del PR #5

Utp-AE incorporo siete pruebas de regresion y realizo
validaciones de TLS y de la configuracion de Render con
asistencia de ChatGPT. Resultados: 421 pruebas aprobadas,
97.35% de cobertura global y 100% de cobertura en render.py.
La comprobacion de SonarCloud del PR actualizado sigue pendiente.


## Validación y cierre — 23 de diciembre de 2026

Utp-AE utilizó ChatGPT como asistencia para diagnosticar
errores de GitHub Actions, configurar Render, validar permisos
de PostgreSQL y organizar las evidencias.

La ejecución efectiva fue realizada por Utp-AE. Se comprobaron
el pipeline, las cabeceras HTTPS, el bloqueo de autenticación
y la recepción de una alerta SMTP.

La revisión cruzada quedó registrada en los PR
[#4](https://github.com/Cristobalpga/sistema-inventario-appsec/pull/4) y [#5](https://github.com/Cristobalpga/sistema-inventario-appsec/pull/5).

La documentación distingue resultados observados, resultados
históricos y aspectos pendientes de comprobación.
