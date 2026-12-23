
Check 7 - Monitoreo y respuesta a incidentes

1. Objetivo

Establecer un procedimiento de detección, análisis, contención y recuperación ante incidentes de seguridad en el sistema de inventario y ventas.

2. Monitoreo de seguridad

De acuerdo con la documentación del proyecto, la aplicación contempla el registro de eventos de seguridad y una interfaz de auditoría para su consulta.

Los principales eventos que se deben monitorear son:

| Evento | Riesgo asociado |
|---|---|
| Intentos fallidos de autenticación | Fuerza bruta |
| Accesos denegados | Acceso no autorizado |
| Cambios de roles y permisos | Elevación de privilegios |
| Modificaciones de inventario | Alteración de información |
| Anulación de ventas | Fraude o manipulación |
| Errores del servidor | Afectación de disponibilidad |

Los registros deben incluir fecha, usuario, acción, resultado e identificador de correlación cuando esté disponible.

No se deben registrar contraseñas, tokens de sesión ni datos sensibles.

3. Procedimiento de respuesta

```mermaid
flowchart TD
    A[Evento sospechoso] --> B[Deteccion]
    B --> C[Analisis y clasificacion]
    C --> D[Contencion]
    D --> E[Erradicacion]
    E --> F[Recuperacion]
    F --> G[Lecciones aprendidas]
```

| Fase | Acción propuesta |
|---|---|
| Detección | Consultar los registros de auditoría e identificar actividades anómalas. |
| Análisis | Determinar el origen, alcance y posible impacto del incidente. |
| Contención | Restringir accesos o invalidar sesiones comprometidas. |
| Erradicación | Corregir la causa del incidente y revisar las configuraciones de seguridad. |
| Recuperación | Restablecer el servicio y verificar su funcionamiento seguro. |
| Lecciones aprendidas | Documentar el incidente y fortalecer los controles preventivos. |

4. Escenario de prueba: intentos fallidos de autenticación

- Amenaza: intento de acceso mediante credenciales incorrectas.
- Activo afectado: cuentas de usuarios.
- Clasificación STRIDE: Spoofing (suplantación de identidad).
- Impacto potencial: acceso no autorizado a información de ventas e inventario.
- Control documentado: bloqueo temporal tras cinco intentos fallidos durante 15 minutos.

Prueba propuesta

1. Utilizar una cuenta ficticia en un entorno autorizado de pruebas.
2. Realizar cinco intentos de autenticación con credenciales incorrectas.
3. Comprobar si el sistema aplica el bloqueo temporal.
4. Consultar la interfaz de auditoría.
5. Verificar que los eventos registrados no contienen contraseñas.
6. Adjuntar capturas y registros reales como evidencia.

Resultado esperado: bloqueo temporal y trazabilidad de los intentos fallidos.

Estado de la prueba: pendiente de ejecución y validación mediante evidencias.
 5. Responsabilidades propuestas

- Administrador: revisar los eventos y gestionar cuentas afectadas.
- Equipo de desarrollo: investigar y corregir vulnerabilidades.
- Responsable de seguridad: evaluar el impacto y documentar el incidente.

## 6. Evidencias y requisitos pendientes

| Requisito | Estado |
|---|---|
| Interfaz de auditoría | Documentada en el informe del proyecto |
| Bloqueo por intentos fallidos | Documentado; requiere validación |
| Procedimiento de respuesta | Definido en este documento |
| Workflow de monitoreo | Pendiente de verificar |
| Endpoint /health público | Pendiente de verificar |
| Alertas por correo electrónico | Pendiente de verificar |
| Registros de una prueba de incidente | Pendiente de adjuntar |

## 7. Conclusión

El monitoreo contribuye a identificar amenazas durante la operación de la aplicación. La respuesta a incidentes complementa los controles preventivos mediante acciones de detección, contención y recuperación.
El cumplimiento definitivo del check requiere validar los mecanismos implementados y adjuntar evidencias reales de su funcionamiento.

## 8. Referencias

- [Controles de seguridad del proyecto](03-controles.md)
- [NIST SP 800-61 Rev. 3](https://doi.org/10.6028/NIST.SP.800-61r3)
