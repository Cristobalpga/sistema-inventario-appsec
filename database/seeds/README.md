# Datos de prueba

`seed_demo` crea un usuario ficticio por rol y muestra una contraseña aleatoria para cada uno. No modifica los que ya existen.

```bash
docker compose exec -e ALLOW_DEMO_DATA=1 web python manage.py seed_demo
```

No lo ejecutes en producción. Los productos y ventas ficticios se añadirán con sus módulos.
