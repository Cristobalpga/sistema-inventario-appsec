# Riesgos residuales

- Quien administre el servidor o la base de datos podría alterar la auditoría. En producción conviene copiarla a un sistema externo.
- Una sola instancia no ofrece alta disponibilidad.
- Las salidas manuales no requieren aprobación; se controlan con motivo obligatorio y reportes.
- Sin MFA, una contraseña robada mediante phishing permite entrar.
- La sesión de Django guarda su identificador en la base de datos; quien pueda leer esa tabla podría suplantar sesiones activas. Los respaldos no la incluyen.
- En local, Docker puede presentar todas las conexiones con la IP de su puerta de enlace, y el límite de tasa se comparte entre todos los clientes. En producción hay que comprobar que Nginx recibe la IP real.
- El bloqueo por usuario e IP no frena un ataque lento repartido entre muchas direcciones. Lo mitigan las contraseñas de 12 caracteres y el registro de fallos; MFA lo reduciría más.
- django-axes guarda temporalmente el texto escrito como usuario en los intentos fallidos. Si alguien escribe ahí su contraseña, quedará en esa tabla hasta que una actividad posterior de acceso limpie los intentos caducados.
- Un Administrador puede generar un código para otro y tomar su cuenta. Queda auditado y cierra las sesiones de la persona afectada.
- Un Supervisor puede anular por sí solo la venta de otra persona y quedarse con el cobro. Lo mitigan el motivo obligatorio y la auditoría; conviene revisar las anulaciones con regularidad.
- La prohibición de anular la propia venta depende de la aplicación, no de una restricción de la base de datos.
- Un CSV exportado queda fuera del control de la aplicación. Se registra quién lo descargó, no qué hace después con él.
- La purga de auditoría depende de que alguien la programe; si no se ejecuta, los datos se conservan más tiempo del aprobado.
- El respaldo es manual y queda en el mismo servidor. Hay que programarlo, copiarlo a otro lugar y guardar la clave aparte: sin ella no se puede restaurar.
- Las alertas se limitan a un aviso en la portada del Administrador. Nadie se entera de un ataque si no entra.
- Tres personas con reportes pesados hacen que las demás reciban 429 hasta que terminen. Es deliberado, para proteger las ventas.
- ZAP explora sin iniciar sesión; las pantallas internas dependen de las pruebas automáticas.
- No ha habido auditoría independiente ni prueba de penetración.
