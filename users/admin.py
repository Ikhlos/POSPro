from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth import get_user_model
from .models import AuditLog, Role, RolePermission

User = get_user_model()


@admin.register(User)
class UserAdmin(BaseUserAdmin):

    # List page
    list_display = ("username", "is_staff", "is_active", "role")
    list_filter = ("is_staff", "is_active", "role")

    def get_queryset(self, request):
        qs = super().get_queryset(request)

        if request.user.is_superuser:
            return qs

        if request.user.role and request.user.role.code == "MANAGER":
            return qs.exclude(role__code="SUPER_ADMIN")

        return qs.filter(id=request.user.id)

    def has_delete_permission(self, request, obj=None):
        if request.user.is_superuser:
            return True

        # Manager superadminni o‘chira olmaydi
        if obj and obj.role and obj.role.code == "SUPER_ADMIN":
            return False

        return True

    def has_module_permission(self, request):
        # CASHIER admin panelga kirmasin
        # if request.user.role and request.user.role.code == "CASHIER":
        #     return False
        return True

    # Detail page fieldsets
    fieldsets = (
        (None, {"fields": ("username", "password")}),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Extra", {"fields": ("role", "is_active_cashier")}),
        ("Important dates", {"fields": ("last_login", "date_joined")}),
    )

    # Add user page
    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": ("username", "password1", "password2", "is_staff", "is_active", "role"),
        }),
    )

    search_fields = ("username",)
    ordering = ("username",)


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("user", "action", "ip_address", "created_at")
    list_filter = ("user", "created_at")
    search_fields = ("action", "user__username")
    ordering = ("-created_at",)

    def get_queryset(self, request):
        qs = super().get_queryset(request)

        # Superuser hammasini ko‘radi
        if request.user.is_superuser:
            return qs

        # MANAGER faqat o‘z filialini ko‘radi (agar branch bo‘lsa)
        if request.user.role and request.user.role.code == "MANAGER":
            return qs.filter(user__branch=request.user.branch)

        # Boshqalar faqat o‘z loglarini ko‘radi
        return qs.filter(user=request.user)

    def has_delete_permission(self, request, obj=None):
        # Logni hech kim o‘chira olmasin
        return False

    def has_change_permission(self, request, obj=None):
        # Logni tahrirlash mumkin emas
        return False


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("name", "code")