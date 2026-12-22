from django.urls import path

from . import views

urlpatterns = [
    path("entrar/", views.login_view, name="login"),
    path("salir/", views.logout_view, name="logout"),
    path("restablecer/", views.redeem_code, name="redeem-code"),
    path("mi-cuenta/contrasena/", views.change_password, name="change-password"),
    path("usuarios/", views.user_list, name="user-list"),
    path("usuarios/nuevo/", views.user_create, name="user-create"),
    path("usuarios/<uuid:user_id>/", views.user_detail, name="user-detail"),
    path("usuarios/<uuid:user_id>/rol/", views.user_role, name="user-role"),
    path("usuarios/<uuid:user_id>/estado/", views.user_state, name="user-state"),
    path("usuarios/<uuid:user_id>/codigo/", views.user_code, name="user-code"),
    path("usuarios/<uuid:user_id>/desbloqueo/", views.user_unlock, name="user-unlock"),
    path("roles/", views.role_list, name="role-list"),
    path("roles/<slug:code>/", views.role_detail, name="role-detail"),
    path("roles/<slug:code>/descuento/", views.role_discount, name="role-discount"),
]
