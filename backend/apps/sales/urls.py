from django.urls import path

from . import views

urlpatterns = [
    path("ventas/", views.sale_list, name="sale-list"),
    path("ventas/nueva/", views.sale_create, name="sale-create"),
    path("ventas/<uuid:sale_id>/", views.sale_detail, name="sale-detail"),
    path("ventas/<uuid:sale_id>/anular/", views.sale_void, name="sale-void"),
]
