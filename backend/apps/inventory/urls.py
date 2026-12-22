from django.urls import path

from . import views
from .models import StockMovement

Kind = StockMovement.Kind
STOCK = "existencias/<uuid:product_id>/"

urlpatterns = [
    path("existencias/", views.stock_list, name="stock-list"),
    path(f"{STOCK}entrada/", views.movement_create, {"kind": Kind.ENTRY}, name="stock-entry"),
    path(f"{STOCK}salida/", views.movement_create, {"kind": Kind.EXIT}, name="stock-exit"),
    path(f"{STOCK}minimo/", views.minimum_update, name="stock-minimum"),
    path(f"{STOCK}ajuste/", views.adjustment_create, name="adjustment-create"),
    path("movimientos/", views.movement_list, name="movement-list"),
    path("ajustes/", views.adjustment_list, name="adjustment-list"),
    path("ajustes/<uuid:adjustment_id>/", views.adjustment_detail, name="adjustment-detail"),
    path(
        "ajustes/<uuid:adjustment_id>/aprobar/", views.adjustment_approve, name="adjustment-approve"
    ),
    path(
        "ajustes/<uuid:adjustment_id>/rechazar/", views.adjustment_reject, name="adjustment-reject"
    ),
]
