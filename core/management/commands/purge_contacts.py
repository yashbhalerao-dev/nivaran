from django.core.management.base import BaseCommand

from agents import privacy


class Command(BaseCommand):
    help = "Remove name, email and phone from complaints that were closed more than the retention period ago (default 90 days)."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=None, help="Override the retention period")

    def handle(self, *args, **opts):
        n = privacy.purge_old_contacts(opts["days"])
        self.stdout.write(self.style.SUCCESS(f"{n} complaint(s) had their contact details removed."))
