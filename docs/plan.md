# Plan por fases

| Fase | Entrega | Se aprueba cuando |
|---|---|---|
| 1–2. Análisis y diseño | Este documento | Apruebas las decisiones de abajo |
| 3. Repositorio | Estructura, configuración y Compose base | La instalación limpia funciona y los servicios están sanos |
| 4a. Acceso | Usuarios, sesiones, roles y base de auditoría | Pasan SEC-01, 02, 03, 07, 11, 13 y 14 |
| 4b. Catálogo | Productos, categorías y precios | Pasan SEC-06 y las pruebas de SKU y precio |
| 4c. Inventario | Movimientos, ajustes y alertas | Pasan SEC-08 y la concurrencia de movimientos |
| 4d. Ventas | Registro, idempotencia y anulación | Pasan SEC-04, 09, INT-01 e INT-02 |
| 4e. Reportes | Reportes, exportación y consulta de auditoría | Pasan SEC-05, 10 y 12 |
| 5. Endurecimiento | Revisión OWASP y regresión | No quedan hallazgos críticos ni altos abiertos |
| 6. DevSecOps | Pipeline, imágenes y restauración | Pasan OPS-01, OPS-02 y el pipeline real en GitHub |
| 7. Cierre | Documentación y riesgos residuales | Se verifican los 18 criterios de aceptación |

La interfaz por rol se construye dentro de cada subfase. `USO_DE_IA.md` se actualiza desde la fase 3 solo con hechos reales. **La revisión humana debes hacerla y describirla tú.**

**Estado:** todas las fases implementadas. Falta la primera ejecución del pipeline en GitHub; consulta los [criterios de aceptación](aceptacion.md).
