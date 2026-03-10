from .models import AuditLog


def write_audit_log(user, action, description="", ip_address=None):
    AuditLog.objects.create(
        user=user,
        action=action,
        description=description,
        ip_address=ip_address
    )