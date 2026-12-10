import secrets

from django.conf import settings
from rest_framework.permissions import BasePermission

from accounts.models import is_demo_user, profile_of
from grievances.models import DEMO_CHANNEL


def officer_key_ok(supplied: str) -> bool:
    key = settings.NIVARAN["OFFICER_KEY"]
    return bool(key) and bool(supplied) and secrets.compare_digest(supplied, key)


class Access:
    """Who is calling an officer endpoint, and what they may see.

    * a signed-in officer sees their own department's cases (and may hand a case to another department),
    * a signed-in supervisor or administrator sees every department,
    * the optional X-Officer-Key header (for evaluators and scripts) is treated as a service account with full view.
    """

    def __init__(self, request):
        user = request.user if getattr(request.user, "is_authenticated", False) else None
        self.user = user
        self.profile = profile_of(user) if user else None
        self.demo = is_demo_user(user)
        self.via_key = officer_key_ok(request.headers.get("X-Officer-Key", ""))

    @classmethod
    def for_user(cls, user):
        """Access for a signed-in user outside an API request (e.g. the photo view)."""
        self = cls.__new__(cls)
        self.user, self.profile, self.via_key = user, profile_of(user), False
        self.demo = is_demo_user(user)
        return self

    @property
    def staff(self) -> bool:
        return self.via_key or bool(self.profile and self.profile.is_staff_role)

    @property
    def wide(self) -> bool:
        return self.via_key or bool(self.profile and self.profile.sees_all_departments)

    @property
    def label(self) -> str:
        if self.user:
            return self.user.get_username()
        return "service-key" if self.via_key else "anonymous"

    def visible(self, qs):
        if self.demo:
            qs = qs.filter(channel=DEMO_CHANNEL)
        if self.wide:
            return qs
        dept = self.profile.department_id if self.profile else None
        return qs.filter(department_id=dept) if dept else qs.none()

    def can_see(self, g) -> bool:
        if self.demo and g.channel != DEMO_CHANNEL:
            return False
        return self.wide or bool(self.profile and self.profile.department_id and g.department_id == self.profile.department_id)


class IsOfficer(BasePermission):
    message = "Sign in with an officer account to continue."

    def has_permission(self, request, view):
        return Access(request).staff


def filer_error(request):
    """None when the caller may file a complaint, add a citizen photo or use the assistant; otherwise (catalogue key, HTTP status).

    A signed-in citizen with a confirmed mobile number may. Staff may not (they work from the officer dashboard), and visitors
    may not unless NIVARAN_ALLOW_ANONYMOUS is on. The officer service key (evaluators and scripts) is let through.
    """
    access = Access(request)
    if access.via_key:
        return None
    if access.demo:
        return "err.demo_read_only", 403
    if access.user:
        if access.profile and access.profile.is_staff_role:
            return "err.citizens_only", 403
        if access.profile and access.profile.phone_verified:
            return None
        if settings.NIVARAN.get("ALLOW_ANONYMOUS_COMPLAINTS"):
            return None
        return "err.verify_needed", 403
    if settings.NIVARAN.get("ALLOW_ANONYMOUS_COMPLAINTS"):
        return None
    return "err.sign_in_needed", 401


def owns(request, g) -> bool:
    """A complaint filed from an account belongs to that citizen alone. One filed without an account (scripts, v1-v3 data) has no owner."""
    user = request.user
    if is_demo_user(user):
        return g.channel == DEMO_CHANNEL and g.citizen_id == user.pk
    if not g.citizen_id:
        return True
    return bool(getattr(user, "is_authenticated", False) and user.pk == g.citizen_id)


class IsSupervisor(BasePermission):
    message = "Supervisors and administrators only."

    def has_permission(self, request, view):
        return Access(request).wide
