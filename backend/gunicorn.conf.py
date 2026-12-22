import os

bind = "0.0.0.0:8000"  # Solo accesible en la red interna de Compose.
workers = int(os.environ.get("GUNICORN_WORKERS", "3"))
timeout = 30
max_requests = 1000
max_requests_jitter = 100
worker_tmp_dir = "/dev/shm"  # nosec B108
control_socket_disable = True
