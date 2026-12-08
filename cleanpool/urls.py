from django.contrib import admin
from django.urls import include, path

from accounts.views import media_file

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("accounts.urls")),
    path("", include("pools.urls")),
    path("media/<path:name>", media_file, name="media_file"),
]
