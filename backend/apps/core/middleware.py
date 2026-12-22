from django.conf import settings

from . import context

CONTENT_SECURITY_POLICY = "; ".join(
    [
        "default-src 'none'",
        "script-src 'self'",
        "style-src 'self'",
        "img-src 'self' data:",
        "font-src 'self'",
        "connect-src 'self'",
        "form-action 'self'",
        "base-uri 'none'",
        "frame-ancestors 'none'",
    ]
)


class RequestContextMiddleware:
    """Fija el ID de correlación y la IP real antes que cualquier otro componente."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if settings.TRUST_PROXY_HEADERS:
            # Nginx sobrescribe X-Forwarded-For con una sola dirección: la del cliente.
            forwarded = context.valid_ip(request.headers.get("X-Forwarded-For"))
            if forwarded:
                request.META["REMOTE_ADDR"] = forwarded
        request.request_id = context.resolve(request.headers.get("X-Request-ID"))
        # No se restablecen al terminar: Django registra los errores 4xx y 5xx después de este
        # punto. La siguiente solicitud siempre los sustituye.
        context.current_request_id.set(request.request_id)
        context.current_ip.set(context.valid_ip(request.META.get("REMOTE_ADDR")))
        response = self.get_response(request)
        response["X-Request-ID"] = request.request_id
        return response


class SecurityHeadersMiddleware:
    """Cabeceras que Django 5.2 no gestiona por sí mismo."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response["Content-Security-Policy"] = CONTENT_SECURITY_POLICY
        response["Permissions-Policy"] = "camera=(), geolocation=(), microphone=(), payment=()"
        response.headers.setdefault("Cache-Control", "no-store")
        return response
