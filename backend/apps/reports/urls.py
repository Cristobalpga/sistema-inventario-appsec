from django.urls import path

from .views import AUDIT, VIEWS

urlpatterns = []
for spec, view, export in VIEWS:
    prefix = f"{spec.slug}/" if spec is AUDIT else f"reportes/{spec.slug}/"
    urlpatterns += [
        path(prefix, view, name=spec.view_name),
        path(f"{prefix}exportar/", export, name=spec.export_name),
    ]
