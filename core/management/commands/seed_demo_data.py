"""Seed synthetic accounts and grievances used by the gated, one-click homepage demo."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import Profile, Role
from core.models import Category, Department
from grievances.models import DEMO_CHANNEL, Grievance, GrievanceEvent, Status

User = get_user_model()

TALUKAS = (
    "Nanded", "Bhokar", "Kinwat", "Biloli", "Deglur", "Hadgaon", "Mudkhed", "Loha",
    "Kandhar", "Ardhapur", "Naigaon", "Umri", "Dharmabad", "Mahur", "Mukhed", "Himayatnagar",
)
CITIZENS = (
    "Asha Pawar", "Ramesh Jadhav", "Sonal Patil", "Vivek Shinde", "Kavita More",
    "Nitin Wagh", "Meena Kadam", "Sagar Deshmukh", "Lata Gaikwad", "Prakash Bhosale",
    "Neha Chavan", "Amol Rathod", "Pooja Kulkarni", "Rahul Jagtap", "Anita Gawande",
)
STATUS_SEQUENCE = (
    Status.SUBMITTED, Status.UNDER_HUMAN_REVIEW, Status.ROUTED, Status.RESOLVED_PENDING, Status.CLOSED,
)
class Command(BaseCommand):
    help = "Add 15 synthetic citizens, 3 department officers, 2 supervisors and 40 sample grievances without deleting data."

    @transaction.atomic
    def handle(self, *args, **options):
        if not Category.objects.exists():
            from core.seed import SeedError, load_all

            try:
                load_all(embed=False)
            except SeedError as exc:
                raise CommandError(f"Could not load reference data needed for demo seeding: {exc}") from exc

        categories = list(Category.objects.select_related("department").order_by("category_id"))
        if not categories:
            raise CommandError("No grievance categories are available; load reference data before seeding demo data.")

        departments = {
            "water": self._department("Water Supply"),
            "works": self._department("Public Works"),
            "sanitation": self._department("Sanitation"),
        }
        now = timezone.now()
        citizens = [
            self._user(
                f"demo.citizen.{index:02d}@nivaran.demo",
                name,
                Role.CITIZEN,
                None,
                phone=f"+910000000{index:03d}",
                language=("hi" if index % 5 == 0 else "mr" if index % 3 == 0 else "en"),
                verified_at=now,
            )
            for index, name in enumerate(CITIZENS, start=1)
        ]
        officers = [
            self._user("demo.officer.water@nivaran.demo", "Anita Shinde", Role.OFFICER, departments["water"]),
            self._user("demo.officer.works@nivaran.demo", "Meera Kulkarni", Role.OFFICER, departments["works"]),
            self._user("demo.officer.sanitation@nivaran.demo", "Sunil Deshmukh", Role.OFFICER, departments["sanitation"]),
        ]
        self._user("demo.supervisor.01@nivaran.demo", "District Supervisor One", Role.SUPERVISOR, None)
        self._user("demo.supervisor.02@nivaran.demo", "District Supervisor Two", Role.SUPERVISOR, None)

        officer_by_department = {user.profile.department_id: user for user in officers}
        added = 0
        for index in range(40):
            marker = f"nivaran-demo-seed-{index + 1:02d}"
            if Grievance.objects.filter(channel=DEMO_CHANNEL, trace_id=marker).exists():
                continue

            category = categories[index % len(categories)]
            status = STATUS_SEQUENCE[index % len(STATUS_SEQUENCE)]
            if category.sensitive and status in (Status.RESOLVED_PENDING, Status.CLOSED):
                status = Status.UNDER_HUMAN_REVIEW

            citizen = citizens[index % len(citizens)]
            officer = officer_by_department.get(category.department_id)
            created_at = now - timedelta(days=(index * 3) % 35, hours=(index * 5) % 24)
            due_at = created_at + timedelta(days=category.sla_days)
            is_resolved = status in (Status.RESOLVED_PENDING, Status.CLOSED)
            resolved_at = created_at + timedelta(days=min(category.sla_days, 2)) if is_resolved else None
            taluka = TALUKAS[index % len(TALUKAS)]
            locality = f"Demo Ward {(index % 12) + 1}"
            detail = (
                f"Synthetic demo report: {category.subcategory.lower()} needs attention near {locality}, "
                f"{taluka}. Residents request an inspection and a progress update."
            )
            grievance = Grievance.objects.create(
                channel=DEMO_CHANNEL,
                language=citizen.profile.language,
                original_text=detail,
                description=detail,
                category=category,
                taluka=taluka,
                locality=locality,
                urgency=category.default_priority,
                people_affected=4 + (index * 7) % 90,
                summary=f"{category.subcategory} reported in {locality}",
                status=status,
                priority=category.default_priority,
                priority_score=float(1 + index % 4),
                confidence=0.82,
                sensitive=category.sensitive,
                identity_hiding=category.identity_hiding,
                requires_human_review=category.sensitive or status == Status.UNDER_HUMAN_REVIEW,
                policy_rule="Synthetic demo record; review and routing are examples only.",
                department=category.department,
                assignee=(officer.get_full_name() if officer else category.default_assignee),
                assigned_to=officer if status in (Status.ROUTED, Status.RESOLVED_PENDING, Status.CLOSED) else None,
                due_at=due_at,
                resolved_at=resolved_at,
                citizen=citizen,
                reporter_key=f"demo-reporter-{index + 1:02d}",
                trace_id=marker,
                created_at=created_at,
            )
            GrievanceEvent.objects.create(
                grievance=grievance,
                timestamp=created_at,
                actor="CITIZEN",
                kind="SUBMITTED",
                to_status=Status.SUBMITTED,
                message="Synthetic demo grievance submitted.",
            )
            if status != Status.SUBMITTED:
                GrievanceEvent.objects.create(
                    grievance=grievance,
                    timestamp=created_at + timedelta(hours=1),
                    actor="HUMAN_OFFICER" if officer else "SYSTEM",
                    kind="STATUS_CHANGED",
                    from_status=Status.SUBMITTED,
                    to_status=status,
                    message="Synthetic demo workflow update.",
                )
            added += 1

        self.stdout.write(self.style.SUCCESS(
            f"Demo seed complete: 15 citizens, 3 officers, 2 supervisors; {added} new grievances added. "
            "Existing records were preserved."
        ))

    def _department(self, name):
        department = Department.objects.filter(name__icontains=name).first()
        if not department:
            raise CommandError(f"No department matching {name!r} exists in reference data.")
        return department

    def _user(self, username, name, role, department, *, phone="", language="en", verified_at=None):
        user, created = User.objects.get_or_create(
            username=username,
            defaults={"email": username, "first_name": name},
        )
        if user.is_superuser or user.is_staff:
            raise CommandError(f"Refusing to use privileged account {username!r} as a demo identity.")
        if created:
            user.set_unusable_password()
        user.email = username
        user.first_name = name
        user.is_active = True
        user.save(update_fields=["email", "first_name", "is_active", "password"])
        defaults = {"role": role, "department": department, "language": language}
        if role == Role.CITIZEN:
            defaults.update(
                phone=phone,
                phone_verified_at=verified_at,
                email_verified_at=verified_at,
                consent_at=verified_at,
            )
        Profile.objects.update_or_create(user=user, defaults=defaults)
        return user
