from django.core.management.base import BaseCommand

from agents.embeddings import get_embedder
from agents.retrieval import embed_history


class Command(BaseCommand):
    help = "(Re-)embed the historical cases with the active embedder (Gemini if a key is set, else local)."

    def add_arguments(self, parser):
        parser.add_argument("--local", action="store_true", help="force the offline local embedder")

    def handle(self, *args, **opts):
        emb = get_embedder(prefer_remote=not opts["local"])
        n = embed_history(emb)
        self.stdout.write(self.style.SUCCESS(f"Embedded {n} cases with {emb.name}"))
