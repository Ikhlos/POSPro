# users/models.py
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone
from django.conf import settings
from datetime import timedelta


class Permission(models.Model):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=100, unique=True)


class Role(models.Model):
    name = models.CharField(max_length=50)
    code = models.CharField(max_length=50, unique=True)
    permissions = models.ManyToManyField(Permission, blank=True)

    def __str__(self):
        return self.name


class RolePermission(models.Model):
    role = models.ForeignKey(Role, on_delete=models.CASCADE)
    can_open_shift = models.BooleanField(default=False)
    can_close_shift = models.BooleanField(default=False)
    can_refund = models.BooleanField(default=False)
    can_discount = models.BooleanField(default=False)
    can_view_reports = models.BooleanField(default=False)


class User(AbstractUser):
    is_active_cashier = models.BooleanField(default=False)
    role = models.ForeignKey(
        Role,
        on_delete=models.SET_NULL,
        null=True
    )

    USERNAME_FIELD = 'username'
    REQUIRED_FIELDS = []

    def is_manager_or_above(self):
        return self.role and self.role.name in ['admin', 'manager']

    def is_seller(self):
        return self.role and self.role.code == 'seller'

    def __str__(self):
        return self.username


class AuditLog(models.Model):
    ACTION_CHOICES = (
        ("CREATE_ORDER", "Create Order"),
        ("DELETE_ORDER", "Delete Order"),
        ("LOGIN", "Login"),
        ("LOGOUT", "Logout"),
        ("PRICE_CHANGE", "Price Change"),
    )
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    action = models.CharField(max_length=50, choices=ACTION_CHOICES)
    description = models.TextField(blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)


class LoginAttempt(models.Model):
    username = models.CharField(max_length=150)
    ip_address = models.GenericIPAddressField()
    created_at = models.DateTimeField(auto_now_add=True)

    @staticmethod
    def is_blocked(username, ip):
        window_time = timezone.now() - timedelta(minutes=10)
        attempts = LoginAttempt.objects.filter(
            username=username,
            ip_address=ip,
            created_at__gte=window_time
        ).count()
        return attempts >= 5