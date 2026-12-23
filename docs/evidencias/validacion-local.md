# Validacion tecnica local

Entorno: Windows, Python 3.13.7 y Docker Compose.
Responsable de la ejecucion: Utp-AE.

## Resultados

- Dependencias instaladas con verificacion de hashes.
- pip check: sin dependencias incompatibles.
- Ruff: sin errores.
- Pytest: 414 pruebas aprobadas.
- Cobertura global: 96.92%.
- Cobertura de ramas de ventas: 100%.
- Cobertura de ramas de inventario: 100%.
- Cobertura de ramas de permisos: 100%.
- Construccion de las dos imagenes Docker: exitosa.
- PostgreSQL, Django y Nginx: healthy.
- Smoke tests: 8 de 8 exitosos.
- Archivos .env, .env.dev y .venv ignorados por Git.

## Correccion adicional

Se corrigio coverage_gate.py para reconocer rutas de
Windows y Linux sin reducir los umbrales de cobertura.

## Revision cruzada documental

Pull Request #4 aprobado e integrado:
https://github.com/Cristobalpga/sistema-inventario-appsec/pull/4

La validacion de GitHub Actions y Render de la nueva
version tecnica permanece pendiente.

## Correcciones posteriores al Quality Gate del PR #5

- Se hizo explicita la verificacion de certificados y hostname TLS
  en alert_email.py, monitor.py y render_deploy.py.
- Se agregaron siete pruebas de regresion.
- Pytest: 421 pruebas aprobadas.
- Cobertura global: 97.35%.
- Cobertura de ramas criticas: 100%.
- Pendiente confirmar el nuevo Quality Gate en SonarCloud.
