# Validacion de Trivy

Ejecucion: 51259749152
Commit: 3072872

- Web: 53 HIGH y 0 CRITICAL.
- Proxy: 82 HIGH y 1 CRITICAL.
- HIGH/CRITICAL con parche disponible: 0.
- Secretos detectados: 0.
- SBOM generado para ambas imagenes.

Se restaura la politica original --ignore-unfixed.
Los informes JSON conservan todos los hallazgos.

Riesgo residual: vulnerabilidades de Debian sin parche,
incluyendo CVE-2026-6653 en libxml2 del proxy.

Referencia:
https://security-tracker.debian.org/tracker/CVE-2026-6653

Render utiliza la imagen web. El proxy no debe exponerse
publicamente sin una nueva evaluacion.

La aceptacion del riesgo residual requiere revision
del equipo y seguimiento de actualizaciones.
