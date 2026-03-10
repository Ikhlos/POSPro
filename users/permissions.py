from rest_framework.permissions import BasePermission


class HasPermission(BasePermission):
    def has_permission(self, request, view):
        required = getattr(view, 'required_permission', None)
        if not required:
            return True

        return request.user.role.permissions.filter(code=required).exists()