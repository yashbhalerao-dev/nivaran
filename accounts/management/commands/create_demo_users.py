"""Create demo accounts so both sides of Nivaran can be shown: a verified citizen, officers of several departments, a supervisor.

Passwords are given on the command line and never stored in code. Demo citizens get a confirmed (made-up) mobile number so
they can file straight away; real citizens confirm theirs with a one-time code.
"""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from accounts.models import Profile, Role
from core.models import Department

User = get_user_model()

# (email, name, role, department-name fragment, mobile, language)
DEMO = [
    ("citizen@nivaran.demo", "Asha Pawar", Role.CITIZEN, None, "+919876500001", "en"),
    ("citizen.mr@nivaran.demo", "Ramesh Jadhav", Role.CITIZEN, None, "+919876500002", "mr"),
    ("officer.works@nivaran.demo", "Meera Kulkarni", Role.OFFICER, "Public Works", "", "en"),
    ("officer.power@nivaran.demo", "Sunil Deshmukh", Role.OFFICER, "Electricity", "", "en"),
    ("officer.water@nivaran.demo", "Anita Shinde", Role.OFFICER, "Water Supply", "", "en"),
    ("officer.women@nivaran.demo", "Pooja Rathod", Role.OFFICER, "Women and Child", "", "en"),
    ("supervisor@nivaran.demo", "District Supervisor", Role.SUPERVISOR, None, "", "en"),
]


class Command(BaseCommand):
    help = "Create demo citizen, officer and supervisor accounts (the password is given on the command line, never stored in code)."

    def add_arguments(self, parser):
        parser.add_argument("--password", required=True, help="Password for all demo accounts (min 8 characters)")

    def handle(self, *args, **opts):
        if len(opts["password"]) < 8:
            raise CommandError("Use a password of at least 8 characters.")
        now = timezone.now()
        for email, name, role, dept_hint, phone, lang in DEMO:
            dept = Department.objects.filter(name__icontains=dept_hint).first() if dept_hint else None
            if dept_hint and not dept:
                raise CommandError(f"No department matching {dept_hint!r}. Run load_seed_data first.")
            user, _ = User.objects.get_or_create(username=email, defaults={"email": email, "first_name": name})
            user.first_name, user.email = name, email
            user.set_password(opts["password"])
            user.save()
            fields = {"role": role, "department": dept, "language": lang}
            if role == Role.CITIZEN:
                fields.update(phone=phone, phone_verified_at=now, email_verified_at=now, consent_at=now)
            Profile.objects.update_or_create(user=user, defaults=fields)
            self.stdout.write(f"{role:<10} {email}" + (f"  ({dept.name})" if dept else "") + (f"  {phone}" if phone else ""))
