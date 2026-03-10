from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.dispatch import receiver
from .models import AuditLog
from .utils import delete_other_sessions

def get_ip(request):
    if not request:
        return None
    return request.META.get("REMOTE_ADDR")


@receiver(user_logged_in)
def log_user_login(sender, request, user, **kwargs):
    AuditLog.objects.create(
        user=user,
        action="LOGIN",
        description=f"User logged in",
        ip_address=get_ip(request)
    )


@receiver(user_logged_out)
def log_user_logout(sender, request, user, **kwargs):
    if user:
        AuditLog.objects.create(
            user=user,
            action="LOGOUT",
            description=f"User logged out",
            ip_address=get_ip(request)
        )


@receiver(user_login_failed)
def log_user_login_failed(sender, credentials, request, **kwargs):
    AuditLog.objects.create(
        user=None,
        action="LOGIN",
        description=f"Failed login for {credentials.get('username')}",
        ip_address=get_ip(request)
    )


@receiver(user_logged_in)
def remove_other_sessions(sender, request, user, **kwargs):
    delete_other_sessions(user)