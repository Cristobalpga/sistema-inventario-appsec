# Riesgos residuales

- Quien administre el servidor o la base de datos podría alterar la auditoría. En producción conviene copiarla a un sistema externo.
- Una sola instancia no ofrece alta disponibilidad.
- Las salidas manuales no requieren aprobación; se controlan con motivo obligatorio y reportes.
- Sin MFA, una contraseña robada mediante phishing permite entrar.
- La sesión de Django guarda su identificador en la base de datos; quien pueda leer esa tabla podría suplantar sesiones activas. Afecta también a los respaldos, que deberán excluir los datos de esa tabla (fase 6).
- En local, Docker puede presentar todas las conexiones con la IP de su puerta de enlace, y el límite de tasa se comparte entre todos los clientes. En producción hay que comprobar que Nginx recibe la IP real.
