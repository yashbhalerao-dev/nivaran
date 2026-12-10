from django.core.management.base import BaseCommand, CommandError

from core.models import Category
from core.seed import SeedError, load_all


class Command(BaseCommand):
    help = "Load the reference CSV datasets (categories, departments, history) and embed the history for RAG."

    def add_arguments(self, parser):
        parser.add_argument("--dir", help="folder with the three CSV files (default: data/seed)")
        parser.add_argument("--reset", action="store_true", help="delete existing history rows first")
        parser.add_argument("--if-empty", action="store_true", help="do nothing when categories are already loaded (safe to run on every start)")
        parser.add_argument("--no-embed", action="store_true", help="skip embedding the history")

    def handle(self, *args, **opts):
        if opts["if_empty"] and Category.objects.exists():
            self.stdout.write("Reference data is already loaded; nothing to do.")
            return
        try:
            result = load_all(opts.get("dir"), reset=opts["reset"], embed=not opts["no_embed"])
        except SeedError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(self.style.SUCCESS(f"Loaded: {result}"))
