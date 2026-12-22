from django.urls import path

from . import views

urlpatterns = [path("clientes/", views.customer_list, name="customer-list")]
