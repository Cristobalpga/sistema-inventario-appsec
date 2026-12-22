# Convenciones de trabajo

**Ramas**

- `main` contiene solo trabajo probado. Conviene protegerla en GitHub: pull request y comprobaciones obligatorias.
- Cada cambio usa una rama corta: `feat/…`, `fix/…`, `docs/…` o `chore/…`.

**Commits**

- Formato [Conventional Commits](https://www.conventionalcommits.org/): `tipo(módulo): descripción`.
- Un commit no mezcla cambios sin relación.

**Código**

- Las vistas validan y autorizan, los servicios aplican reglas y transacciones, y los modelos definen datos.
- Un módulo usa los servicios de otro, no sus tablas.
- Toda regla de seguridad lleva una prueba; toda vulnerabilidad corregida, una de regresión.
- Las excepciones a Ruff o Bandit se marcan en la línea afectada.

**Migraciones**

- Una migración ya publicada no se edita.
- La que cree una tabla concede en ella `UPDATE` o `DELETE` a `inventario_app` solo si hace falta.
- Las que borren datos se explican y aprueban antes de ejecutarse.

**Dependencias**

1. Edita `backend/requirements.in` (ejecución) o `backend/requirements-dev.in` (desarrollo).
2. Ejecuta `python deploy/scripts/lock.py`.
3. Incluye ambos bloqueos en el mismo commit.
