from django.urls import path

from . import views

urlpatterns = [
    path("productos/", views.product_list, name="product-list"),
    path("productos/nuevo/", views.product_create, name="product-create"),
    path("productos/<uuid:product_id>/", views.product_detail, name="product-detail"),
    path("productos/<uuid:product_id>/editar/", views.product_update, name="product-update"),
    path("productos/<uuid:product_id>/precio/", views.product_price, name="product-price"),
    path("productos/<uuid:product_id>/estado/", views.product_state, name="product-state"),
    path("categorias/", views.category_list, name="category-list"),
    path("categorias/nueva/", views.category_create, name="category-create"),
    path("categorias/<uuid:category_id>/", views.category_update, name="category-update"),
    path("categorias/<uuid:category_id>/estado/", views.category_state, name="category-state"),
]
