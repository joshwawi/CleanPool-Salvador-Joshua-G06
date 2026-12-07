from django.contrib import admin

from .models import User


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("email", "full_name", "role", "is_verified", "status", "created_at")
    list_filter = ("role", "is_verified", "status")
    search_fields = ("email", "full_name")
    exclude = ("password", "groups", "user_permissions")
