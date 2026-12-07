from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("", views.dashboard_redirect, name="dashboard"),
    path("register/", views.register_view, name="register"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("dashboard/client/", views.client_dashboard, name="client_dashboard"),
    path("dashboard/provider/", views.provider_dashboard, name="provider_dashboard"),
    path("dashboard/admin/", views.admin_dashboard, name="admin_dashboard"),
    path("manage/providers/", views.admin_providers, name="admin_providers"),
    path("manage/providers/<int:pk>/<str:action>/", views.provider_verify, name="provider_verify"),
    path("profile/", views.profile_view, name="profile"),
    path("profile/edit/", views.profile_edit, name="profile_edit"),
]
