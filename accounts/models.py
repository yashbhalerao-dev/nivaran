"""Accounts: citizens sign up themselves and verify their mobile number; officers and supervisors are created by an administrator."""
from django.conf import settings
from django.db import models
from django.db.models import Q

from core.models import Department


class Role(models.TextChoices):
    CITIZEN = "CITIZEN", "Citizen"
    OFFICER = "OFFICER", "Department officer"
    SUPERVISOR = "SUPERVISOR", "District supervisor"
    ADMIN = "ADMIN", "Administrator"


STAFF_ROLES = {Role.OFFICER, Role.SUPERVISOR, Role.ADMIN}
WIDE_ROLES = {Role.SUPERVISOR, Role.ADMIN}  # see every department


def is_demo_user(user) -> bool:
    """Whether this reserved synthetic account is being used for a public demo session."""
    if not user or not getattr(user, "is_authenticated", False):
        return False
    username = user.get_username()
    return username.startswith("demo.") and username.endswith("@nivaran.demo")


class Profile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    role = models.CharField(max_length=12, choices=Role.choices, default=Role.CITIZEN)
    department = models.ForeignKey(Department, null=True, blank=True, on_delete=models.PROTECT, related_name="staff")
    phone = models.CharField(max_length=20, blank=True)  # +91XXXXXXXXXX, private: staff only ever see it masked
    language = models.CharField(max_length=4, default="en")
    # v4: who is behind an account. A complaint or photo can be traced to a person whose mobile was confirmed by a one-time code.
    phone_verified_at = models.DateTimeField(null=True, blank=True)
    email_verified_at = models.DateTimeField(null=True, blank=True)
    consent_at = models.DateTimeField(null=True, blank=True)  # when the person agreed to the private-details notice at sign-up

    class Meta:
        constraints = [models.UniqueConstraint(fields=["phone"], condition=~Q(phone=""), name="uniq_profile_phone")]

    def __str__(self) -> str:
        return f"{self.user.get_username()} ({self.role})"

    @property
    def is_staff_role(self) -> bool:
        return self.role in STAFF_ROLES

    @property
    def phone_verified(self) -> bool:
        return self.phone_verified_at is not None

    @property
    def email_verified(self) -> bool:
        return self.email_verified_at is not None

    @property
    def can_file(self) -> bool:
        """Only a citizen whose mobile number is confirmed may file a complaint or add a photo (staff never do)."""
        return self.role == Role.CITIZEN and self.phone_verified

    @property
    def sees_all_departments(self) -> bool:
        return self.role in WIDE_ROLES


def profile_of(user):
    """The user's profile, or None for anonymous users."""
    if not user or not getattr(user, "is_authenticated", False):
        return None
    profile = getattr(user, "profile", None)
    if profile is None:
        profile = Profile.objects.create(user=user, role=Role.ADMIN if user.is_superuser else Role.CITIZEN)
    return profile


class LoginThrottle(models.Model):
    """Failed sign-in counter (hashed key). See accounts/throttle.py."""
    key = models.CharField(max_length=40, unique=True)
    attempts = models.PositiveIntegerField(default=0)
    window_start = models.DateTimeField()
    locked_until = models.DateTimeField(null=True, blank=True)


class OtpChallenge(models.Model):
    """A one-time code sent to a mobile number or e-mail address. Only a salted hash of the code is stored."""
    SMS, EMAIL = "sms", "email"
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="otp_challenges")
    channel = models.CharField(max_length=5, choices=[(SMS, "SMS"), (EMAIL, "Email")])
    salt = models.CharField(max_length=16)
    code_hash = models.CharField(max_length=64)
    created_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    consumed_at = models.DateTimeField(null=True, blank=True)
    delivery = models.CharField(max_length=20, default="demo")  # demo | smtp | twilio-sms: what really happened to the code

    class Meta:
        indexes = [models.Index(fields=["user", "channel", "-created_at"])]
