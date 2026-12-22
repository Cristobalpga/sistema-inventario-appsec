# Datos de prueba

`seed_demo` crea un usuario ficticio por rol, con una contraseña aleatoria que muestra una sola vez, y cuatro productos en tres categorías, con existencias y un mínimo de 10 unidades. No modifica los que ya existen.

```bash
docker compose exec -e ALLOW_DEMO_DATA=1 web python manage.py seed_demo
```

No lo ejecutes en producción. Las ventas ficticias se añadirán con su módulo.
