from django.urls import path

from . import views

urlpatterns = [
    path("mis-compras/", views.purchase_list, name="purchase-list"),
    path("mis-compras/<uuid:sale_id>/", views.purchase_detail, name="purchase-detail"),
    path("mis-datos/", views.own_profile, name="own-profile"),
]
