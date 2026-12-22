# Guía para Ubuntu Server

Instala el sistema en una máquina virtual y lo abre desde el navegador de tu equipo.

## 1. Crear la máquina virtual

| Recurso | Valor |
|---|---|
| Sistema | Ubuntu Server 24.04 LTS |
| Procesador | 2 núcleos |
| Memoria | 4 GB |
| Disco | 25 GB |
| Red | Adaptador puente |

Durante la instalación, marca **Install OpenSSH server**.

Al terminar, inicia sesión en la máquina y consulta su dirección IP:

```bash
hostname -I
```

## 2. Entrar desde tu equipo

En PowerShell, cambia `USUARIO` y `IP`:

```powershell
ssh -L 8443:localhost:8443 USUARIO@IP
```

Este comando también permite abrir la aplicación desde tu navegador. Mantén la ventana abierta mientras la uses.

Si tienes el sistema funcionando en Docker Desktop, detenlo antes: ocupa el mismo puerto.

Los pasos siguientes se ejecutan **en esa ventana**, dentro de Ubuntu.

## 3. Instalar Docker

```bash
sudo apt update && sudo apt install -y ca-certificates curl git python3
```

```bash
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
```

```bash
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | sudo tee /etc/apt/sources.list.d/docker.list
```

```bash
sudo apt update && sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
```

Permite usar Docker sin `sudo`. Ese permiso equivale a ser administrador, así que concédelo solo a tu usuario:

```bash
sudo usermod -aG docker $USER
```

Escribe `exit`, vuelve a entrar con el comando del paso 2 y comprueba la instalación:

```bash
docker compose version
```

## 4. Descargar e iniciar el sistema

```bash
git clone https://github.com/Cristobalpga/sistema-inventario-appsec.git
```

```bash
cd sistema-inventario-appsec
```

Genera el archivo `.env` con claves propias de esta máquina:

```bash
python3 deploy/scripts/init_env.py
```

Construye e inicia. La primera vez tarda varios minutos:

```bash
docker compose build
```

```bash
docker compose up -d --wait
```

Comprueba el resultado. Deben aparecer 7 líneas con `OK`:

```bash
python3 deploy/scripts/smoke.py
```

## 5. Crear los datos de prueba

```bash
docker compose exec -e ALLOW_DEMO_DATA=1 web python manage.py seed_demo
```

Muestra **una sola vez** las contraseñas de `demo.admin`, `demo.supervisor`, `demo.inventario`, `demo.cajero` y los clientes de prueba. Guárdalas.

## 6. Abrir la aplicación

En el navegador de tu equipo: **https://localhost:8443**

El navegador avisa de que el certificado no es de confianza. Es normal: se genera en la propia máquina. Elige la opción avanzada y continúa.

## 7. Activar el cortafuegos

```bash
sudo ufw allow OpenSSH
```

```bash
sudo ufw enable
```

No abras el puerto 8443. La aplicación solo escucha dentro de la máquina y se accede a ella por SSH.

## Uso diario

Ejecuta estos comandos dentro de `sistema-inventario-appsec`.

| Para | Comando |
|---|---|
| Ver el estado | `docker compose ps` |
| Ver los registros | `docker compose logs -f web` |
| Detener | `docker compose stop` |
| Volver a iniciar | `docker compose up -d --wait` |
| Actualizar | `git pull`, `docker compose build` y `docker compose up -d --wait` |

Tras reiniciar la máquina, el sistema arranca solo, salvo que lo hayas detenido.

**No uses `docker compose down -v`:** borra la base de datos.

## Si algo falla

| Problema | Solución |
|---|---|
| `permission denied` al usar Docker | Sal con `exit` y vuelve a entrar |
| El navegador no abre la página | Comprueba que la ventana de SSH sigue abierta y que `docker compose ps` muestra los servicios como `healthy` |
| `Address already in use` al conectar por SSH | Detén la copia de Docker Desktop y vuelve a conectar |
| `hostname -I` no muestra una IP de tu red | Revisa que la red de la máquina virtual sea adaptador puente |
| Un servicio no arranca | `docker compose logs` y busca la primera línea con `ERROR` |

Esta guía es para una demostración. Publicar el sistema en Internet requiere un dominio, un certificado válido y la configuración de `docker-compose.prod.yml`, descrita en el [README](../README.md).
