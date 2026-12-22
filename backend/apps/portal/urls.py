from django.urls import path

from . import views

urlpatterns = [
    path("registro/", views.register, name="register"),
    path("mis-compras/", views.purchase_list, name="purchase-list"),
    path("mis-compras/<uuid:sale_id>/", views.purchase_detail, name="purchase-detail"),
    path("mis-datos/", views.own_profile, name="own-profile"),
    path("mis-datos/editar/", views.edit_contact, name="edit-contact"),
    path("mis-tarjetas/nueva/", views.card_create, name="card-create"),
    path("mis-tarjetas/<uuid:card_id>/editar/", views.card_edit, name="card-edit"),
    path("mis-tarjetas/<uuid:card_id>/eliminar/", views.card_delete, name="card-delete"),
    path("mi-actividad/", views.activity, name="own-activity"),
]
