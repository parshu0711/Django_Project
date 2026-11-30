"""DRF permission classes. Kept free of view imports: DRF loads them from settings while its views import."""
from rest_framework.permissions import BasePermission


class SensorScopePermission(BasePermission):
    """Sensor accounts may only upload telemetry; every other endpoint is closed to them."""

    message = "Sensor accounts can only upload telemetry readings."

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated or not getattr(user, "is_sensor", False):
            return True
        return request.method == "POST" and getattr(view, "sensor_writable", False)


class RoleWritePermission(BasePermission):
    """
    Writes follow the same role table as the web pages (accounts.permissions.RULES).
    A viewset opts in with `permission_key = "<url_base>"`; reads are never affected.
    Sensor accounts are left to SensorScopePermission.
    """

    message = "Your role can't make this change."

    def has_permission(self, request, view):
        from accounts import permissions  # lazy: DRF imports this module while settings load

        key = getattr(view, "permission_key", None)
        user = request.user
        if key is None or request.method in ("GET", "HEAD", "OPTIONS") or getattr(user, "is_sensor", False):
            return True
        if request.method == "POST":
            allowed, action = permissions.can_create(user, key), "add"
        else:
            allowed, action = permissions.can_edit(user, key), "edit"
        if not allowed and user.is_authenticated:
            self.message = permissions.denied_message(user, key, action)
        return allowed
