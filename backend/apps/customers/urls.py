from django.urls import path

from . import views

urlpatterns = [
    path("clientes/", views.customer_list, name="customer-list"),
    path("clientes/<uuid:customer_id>/acceso/", views.customer_access, name="customer-access"),
    path("clientes/<uuid:customer_id>/verificar/", views.customer_verify, name="customer-verify"),
]
