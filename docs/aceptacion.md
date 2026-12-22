# Criterios de aceptación

Estado al 2026-12-22. Los detalles están en los [resultados de pruebas](testing/resultados.md).

| N.º | Criterio | Estado | Evidencia |
|---|---|---|---|
| 1 | Iniciar y cerrar sesión | Cumplido | `test_sessions.py` y pruebas de navegador |
| 2 | Roles y matriz de permisos | Cumplido | [RBAC](security/rbac.md) |
| 3 | Permisos validados en el backend | Cumplido | Cada ruta contra cada rol en `test_access.py` |
| 4 | Autorización por objeto e IDOR | Cumplido | SEC-08, 09, 16 y 20 |
| 5 | Argon2id | Cumplido | `test_password_is_stored_with_argon2id` |
| 6 | Sesiones y CSRF | Cumplido | SEC-02, 03 y 19 |
| 7 | Entradas validadas y consultas seguras | Cumplido | SEC-04, 05 y 06 |
| 8 | Ventas e inventario transaccionales | Cumplido | INT-01, INT-02 y pruebas de concurrencia |
| 9 | Sin secretos en repositorio ni registros | Cumplido | Gitleaks en todo el historial y SEC-14 |
| 10 | DFD y STRIDE | Cumplido | [DFD](diagrams/dfd.mmd) y [26 amenazas](threat-model/stride-matrix.md) |
| 11 | Riesgos OWASP documentados y probados | Cumplido | [Revisión OWASP](security/owasp-top10-2025.md) |
| 12 | Pruebas ejecutadas y documentadas | Cumplido | 400 pruebas aprobadas |
| 13 | Pipeline configurado y verificable | **Pendiente** | Configurado en `pipeline.yml`; sus herramientas se ejecutaron en local; falta su primera ejecución en GitHub |
| 14 | Arranque con Docker Compose | Cumplido | `smoke.py`, 7 de 7 |
| 15 | Instalación limpia siguiendo el README | Cumplido en Linux | Clon limpio de la fase 4e. La persona responsable la instaló también en Windows. Sin probar en macOS |
| 16 | `Requirements.txt` con versiones controladas | Cumplido | Versiones y hashes fijos |
| 17 | `USO_DE_IA.md` veraz | Cumplido por la herramienta | Falta la revisión humana, que debe describir quien la haga |
| 18 | Documentación para instalar, ejecutar, probar y mantener | Cumplido | [README](../README.md) |

## Pendiente de la persona responsable

1. Crear `SONAR_TOKEN` en GitHub, subir el repositorio y comprobar que el pipeline termina en verde.
2. Revisar el código y completar la sección humana de `USO_DE_IA.md`.
3. Escribir el nombre del titular en `LICENSE`.
4. En GitHub, activar el reporte privado de vulnerabilidades y proteger `main`.
