"""The written documentation must keep up with the code."""
import re
from pathlib import Path

from api import urls as api_urls
from web import urls as web_urls

ROOT = Path(__file__).resolve().parent.parent


def _plain(route: str) -> str:
    return re.sub(r"<str:(\w+)>", r"<\1>", str(route))


def test_every_api_route_is_documented():
    text = (ROOT / "docs" / "API.md").read_text()
    missing = [r for r in (f"/api/{_plain(p.pattern)}" for p in api_urls.urlpatterns) if r not in text]
    assert not missing, f"Add these routes to docs/API.md: {missing}"


def test_every_page_is_listed_in_the_readme():
    text = (ROOT / "README.md").read_text()
    pages = [f"/{_plain(p.pattern)}" for p in web_urls.urlpatterns if _plain(p.pattern) not in {"", "manifest.webmanifest", "sw.js", "offline/"}]
    # pages that share a table row are written as one path in the readme; accept a match on the first path segment
    missing = [p for p in pages if p not in text and p.rsplit("/", 2)[0] + "/" not in text]
    assert not missing, f"Add these pages to README.md: {missing}"


def test_every_environment_variable_is_in_the_example_file():
    settings_text = (ROOT / "config" / "settings.py").read_text() + (ROOT / "config" / "security.py").read_text()
    example = (ROOT / ".env.example").read_text()
    used = set(re.findall(r"""(?:getenv|env_bool|environ\.get|environ\[)\(?\s*["']([A-Z][A-Z0-9_]+)["']""", settings_text))
    internal = {"VERCEL", "DJANGO_SETTINGS_MODULE", "TEST_DATABASE_URL"}
    missing = sorted(v for v in used - internal if v not in example)
    assert not missing, f"Add these variables to .env.example: {missing}"
