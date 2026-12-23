import os

bind = f"0.0.0.0:{int(os.environ.get('PORT', '8000'))}"
workers = int(os.environ.get("GUNICORN_WORKERS", "3"))
# Nginx admite como mucho tres reportes a la vez: con cuatro hilos por proceso siempre queda uno
# libre para vender. El límite de memoria del contenedor cuenta con varios Argon2 simultáneos.
threads = int(os.environ.get("GUNICORN_THREADS", "4"))
timeout = 30
max_requests = 1000
max_requests_jitter = 100
worker_tmp_dir = "/dev/shm"  # nosec B108
control_socket_disable = True
