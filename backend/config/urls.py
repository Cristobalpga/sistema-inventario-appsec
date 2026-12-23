from django.urls import include, path

from apps.core import views

urlpatterns = [
    path("", views.home, name="home"),
    path("", include("apps.accounts.urls")),
    path("", include("apps.catalog.urls")),
    path("", include("apps.customers.urls")),
    path("", include("apps.inventory.urls")),
    path("", include("apps.portal.urls")),
    path("", include("apps.sales.urls")),
    path("", include("apps.reports.urls")),
    path("health", views.ready, name="health-public"),
    path("healthz/live", views.live, name="health-live"),
    path("healthz/ready", views.ready, name="health-ready"),
]
