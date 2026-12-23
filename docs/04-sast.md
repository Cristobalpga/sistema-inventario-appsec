# Check 4: Análisis estático (SAST) con SonarQube Cloud

Proyecto: https://sonarcloud.io/project/overview?id=Cristobalpga_sistema-inventario-appsec

Repositorio: https://github.com/Cristobalpga/sistema-inventario-appsec

## 1. Configuración

- El repositorio está conectado a SonarQube Cloud con el proyecto público `Cristobalpga_sistema-inventario-appsec`.
- El análisis corre dentro del pipeline de GitHub Actions (`.github/workflows/pipeline.yml`, job "SAST con SonarQube Cloud"). Recibe también la cobertura de pytest y el informe de Bandit.
- Configuración del análisis: `sonar-project.properties`.
- El Quality Gate de SonarQube solo evalúa el código nuevo. Por eso el pipeline añade una comprobación propia sobre todo el código (`deploy/scripts/sonar_gate.py`): se detiene si queda una vulnerabilidad, un error o un punto de seguridad sin revisar.

## 2. Resultado historico del 22 de diciembre de 2026

Medido el 22 de diciembre de 2026, rama `main`, versión `e000c05`.

| Medida | Resultado |
|---|---|
| Quality Gate | Passed (todas las condiciones superadas) |
| Vulnerabilidades | 0 |
| Errores (bugs) | 0 |
| Security Hotspots pendientes | 0 (Security Review Rating: A) |
| Cobertura de pruebas | 97,0 % |
| Duplicación | 0,0 % |
| Issues abiertos | 1 (aviso de accesibilidad) |

Evidencia: captura del panel en `docs/evidencias/sonar-quality-gate.png`.

Ejecución del pipeline con el análisis en verde: https://github.com/Cristobalpga/sistema-inventario-appsec/actions/runs/51022846690

## 3. Historial del análisis

- El primer análisis en SonarQube Cloud detuvo el pipeline con 8 vulnerabilidades.
- El análisis siguiente encontró una más.
- Se corrigieron todas (sección 6 muestra cuatro de ellas con su antes y después).
- Los falsos positivos se excluyeron uno por uno, con su motivo (sección 5).

## 4. Triage de Security Hotspots

El 22 de diciembre de 2026, en la rama `main`, SonarQube Cloud no reporta ningún Security Hotspot: ni pendientes de revisión ni revisados (los filtros *To review* y *Reviewed* salen vacíos, con el mensaje "There are no Security Hotspots to review") y el *Security Review Rating* es A. Por eso no hubo hotspots que marcar como seguros. Los riesgos que sí se detectaron salieron como vulnerabilidades (sección 6) o como falsos positivos (sección 5).

El pipeline añade una comprobación propia (`deploy/scripts/sonar_gate.py`) que detiene la publicación si aparece un punto de seguridad sin revisar.

Evidencia: captura de la pestaña *Security Hotspots* en `docs/evidencias/sonar-hotspots.png`.

## 5. Falsos positivos excluidos

Cada exclusión se limita a una regla en un archivo, nunca a la regla completa. Están declaradas en `sonar-project.properties`.

| Regla | Archivo | Motivo |
|---|---|---|
| `python:S2068` (credencial en el código) | `backend/apps/audit/actions.py` | «password» es el nombre de una acción de auditoría y su texto visible, no una credencial. |
| `python:S5443` (directorio de escritura pública) | `backend/gunicorn.conf.py` | `/dev/shm` es la memoria propia del contenedor; no la comparte con otros procesos. |
| `python:S4830` (certificado no verificado) | `deploy/scripts/smoke.py` | El certificado local es autofirmado y el script solo consulta el propio equipo. |
| `python:S5527` (nombre de host no verificado) | `deploy/scripts/smoke.py` | Mismo motivo: el script solo consulta el propio equipo. |

## 6. Hallazgos corregidos (antes y después)

### Hallazgo 1: instalación de dependencias que podía ejecutar código de terceros (CWE-829)

- **Riesgo:** instalar un paquete desde su código fuente puede ejecutar código ajeno durante la instalación.
- **Antes** (`backend/Dockerfile`):
  ```
  RUN pip install --no-cache-dir --no-deps --require-hashes -r requirements.lock \
  ```
  y en `.github/workflows/pipeline.yml`:
  ```
  - run: pip install --require-hashes -r Requirements.txt
  ```
- **Después:**
  ```
  RUN pip install --no-cache-dir --no-deps --only-binary :all: --require-hashes -r requirements.lock \
  ```
  ```
  - run: "pip install --only-binary :all: --require-hashes -r Requirements.txt"
  ```
- **Resultado:** solo se instalan paquetes ya compilados y con su huella (hash) verificada.
- **Commits:** `f4bc4cc` (Dockerfile) y `d3cc362` (pipeline.yml).

### Hallazgo 2: carpeta de informes con escritura para todos (CWE-732)

- **Riesgo:** permisos 777 en una carpeta compartida con un contenedor.
- **Antes** (`.github/workflows/pipeline.yml`):
  ```
  chmod 777 reports
  docker run --rm --network host -v "$PWD/reports:/zap/wrk" "$ZAP" \
  ```
- **Después:**
  ```
  # ZAP funciona con el usuario 1000: solo se le da esta carpeta.
  sudo install -d -o 1000 -g 1000 -m 755 reports/zap
  docker run --rm --network host -v "$PWD/reports/zap:/zap/wrk" "$ZAP" \
  ```
- **Resultado:** ZAP recibe una carpeta propia, con permisos 755 y dueño fijo, en lugar de una carpeta abierta a todos.
- **Commit:** `d3cc362`.

### Hallazgo 3: argumentos de un script que llegaban a un comando (CWE-88)

- **Riesgo:** los argumentos pasados por quien ejecuta el script se añadían tal cual al comando.
- **Antes** (`deploy/scripts/lock.py`):
  ```
  "--output-file", output, "--quiet", *sys.argv[1:],
  ```
- **Después:**
  ```
  # Los argumentos nunca llegan al comando: solo deciden si se añade una opción fija.
  upgrade = sys.argv[1:] == ["--upgrade"]
  if sys.argv[1:] and not upgrade:
      raise SystemExit("Uso: python deploy/scripts/lock.py [--upgrade]")
  ...
  "--output-file", output, "--quiet",
  ...
  if upgrade:
      command.append("--upgrade")
  ```
- **Resultado:** el script solo admite una opción conocida y los argumentos nunca se copian al comando.
- **Commit:** `d3cc362`.

### Hallazgo 4: script que leía la ruta de archivo que se le indicara (CWE-22)

- **Riesgo:** recorrido de rutas: el script podía leer cualquier archivo indicado como argumento.
- **Antes** (`deploy/scripts/sonar_gate.py`):
  ```
  path = Path(sys.argv[1] if len(sys.argv) > 1 else ".scannerwork/report-task.txt")
  ```
- **Después:**
  ```
  path = Path(".scannerwork/report-task.txt")
  ```
- **Resultado:** la ruta es fija; el script ya no lee archivos arbitrarios.
- **Commit:** `3bdace2`.

> Correspondencia con el análisis de vulnerabilidades (`02-analisis-de-vulnerabilidades.md`): Hallazgo 1 = V-05, 2 = V-06, 3 = V-07, 4 = V-08.

## 7. Conclusión

- El Quality Gate de la version historica estaba en verde, sin vulnerabilidades ni errores, y con 0 hotspots pendientes.
- Los hallazgos se corrigieron en el código, con commits que lo demuestran. Las exclusiones tienen justificación individual.
- El análisis forma parte del pipeline: una vulnerabilidad o un punto de seguridad pendiente detiene la publicación.
- Pendiente conocido: 1 aviso de accesibilidad abierto, que no afecta la seguridad.

> Parte de este documento se redactó con ayuda de Claude (Anthropic). Está declarado en `USO_DE_IA.md`.


## 8. Actualizacion del PR #5

El analisis inicial del PR #5 reporto 22.2% de cobertura
en codigo nuevo y Security Rating D, incluyendo tres alertas
relacionadas con la verificacion TLS.

Cambios realizados:

- Verificacion explicita de certificados y hostname en los
  scripts alert_email.py, monitor.py y render_deploy.py.
- Siete pruebas adicionales de configuracion cloud y TLS.
- 421 pruebas aprobadas, cobertura global de 97.35%.
- Cobertura de render.py: 100%.
- Cobertura de ramas criticas: 100%.

[Pull Request #5](https://github.com/Cristobalpga/sistema-inventario-appsec/pull/5)

[Correccion TLS y cobertura](https://github.com/Cristobalpga/sistema-inventario-appsec/commit/a1e50c6)

La versión corregida superó el pipeline del PR #5 y la ejecución final de producción. Las capturas historicas no acreditan
por si solas la seguridad de esta version.

Las exclusiones existentes se limitan a reglas y archivos
especificos; deben revisarse individualmente y no utilizarse
para ocultar nuevos hallazgos. El smoke test con certificado
autofirmado se limita al entorno local.


## Validación posterior al despliegue

El PR #5 fue integrado después de corregir los hallazgos TLS
y agregar pruebas de regresión.

Resultados locales registrados:

- 421 pruebas aprobadas.
- Cobertura global: 97.35%.
- Cobertura de ramas críticas: 100%.
- Cobertura de render.py: 100%.

Evidencias:

- [PR #5](https://github.com/Cristobalpga/sistema-inventario-appsec/pull/5).
- [Corrección TLS](https://github.com/Cristobalpga/sistema-inventario-appsec/commit/a1e50c6).
- [Pipeline final](https://github.com/Cristobalpga/sistema-inventario-appsec/actions/runs/51274548797).
- [Análisis SonarQube Cloud](https://sonarcloud.io/dashboard?id=Cristobalpga_sistema-inventario-appsec).

Las capturas históricas se conservan. El estado individual
de los hotspots de la versión final debe quedar respaldado
por el panel de SonarQube Cloud.
