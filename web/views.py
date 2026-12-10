"""Server-rendered shells. All data is fetched by small JS modules from /api/, so the pages stay thin.

Two experiences share one codebase: the citizen pages (report, my complaints, a complaint) and the officer pages (dashboard,
case, map, deadlines, AI activity). Access is decided here and in the API on the server; the navigation only follows it.
"""
from __future__ import annotations

from django.contrib.staticfiles import finders
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST

from accounts.access import citizen_required, public_only, staff_required
from accounts.models import is_demo_user, profile_of
from agents.chat import REF_RE
from agents import media
from grievances.models import DEMO_CHANNEL, Attachment, ContactMessage, Grievance

from core import i18n


@require_POST
def set_language(request):
    """Remember the reader's language (cookie, and the account's saved language when signed in), then go back where they were."""
    lang = i18n.normalise(request.POST.get("lang"))
    nxt = request.POST.get("next") or request.META.get("HTTP_REFERER") or "/"
    if not url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
        nxt = "/"
    resp = redirect(nxt)
    resp.set_cookie(i18n.LANG_COOKIE, lang, max_age=365 * 86400, samesite="Lax")
    p = profile_of(request.user) if request.user.is_authenticated else None
    if p and p.language != lang:
        p.language = lang
        p.save(update_fields=["language"])
    return resp


def i18n_json(request, lang):
    """Every non-page string for one language, for the browser scripts. Cached for a day; the ?v= hash busts it on deploy."""
    resp = JsonResponse(i18n.for_js(lang), json_dumps_params={"ensure_ascii": False})
    resp["Cache-Control"] = "public, max-age=86400"
    return resp


@public_only
@ensure_csrf_cookie
def home(request):
    return render(request, "web/home.html", {"nav": "home"})


def track_form(request):
    """The old "enter a reference number" page. Complaints now live in the account, so this leads there."""
    return redirect("my")


@ensure_csrf_cookie
def track(request, ref):
    """One complaint. A complaint filed from an account is shown only to that citizen; staff use the officer case page."""
    if not REF_RE.fullmatch(ref):
        raise Http404("Not a reference number")
    g = Grievance.objects.filter(reference_no=ref.upper()).only("citizen_id").first()
    if g is None:
        raise Http404("Unknown complaint")
    if g.citizen_id:
        if not request.user.is_authenticated:
            return redirect(f"{reverse('login')}?next={reverse('track', kwargs={'ref': ref.upper()})}")
        p = profile_of(request.user)
        if p and p.is_staff_role:
            return redirect("officer_case", ref=ref.upper())
        if request.user.pk != g.citizen_id:
            raise Http404("Unknown complaint")  # do not reveal that it exists
    return render(request, "web/track.html", {"ref": ref.upper(), "nav": "account"})


@citizen_required
@ensure_csrf_cookie
def my_complaints(request):
    return render(request, "web/my.html", {"nav": "account"})


@staff_required
@ensure_csrf_cookie
def insights(request):
    return render(request, "web/insights.html", {"nav": "insights"})


def transparency(request):
    return render(request, "web/transparency.html", {"nav": "transparency"})


@staff_required
@ensure_csrf_cookie
def officer_map(request):
    return render(request, "web/officer_map.html", {"nav": "map"})


def offline(request):
    return render(request, "web/offline.html")


def manifest(request):
    from django.templatetags.static import static

    lang = i18n.request_lang(request)
    data = {
        "name": "Nivaran", "short_name": "Nivaran", "description": i18n.tr("common.tagline", lang),
        "start_url": "/", "scope": "/", "display": "standalone", "background_color": "#ffffff", "theme_color": "#3B5D17",
        "lang": {"en": "en-IN", "hi": "hi-IN", "mr": "mr-IN"}[lang],
        "icons": [{"src": static("web/icons/icon-192.png"), "sizes": "192x192", "type": "image/png", "purpose": "any"},
                  {"src": static("web/icons/icon-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "any"},
                  {"src": static("web/icons/icon-maskable-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "maskable"}],
    }
    return JsonResponse(data, content_type="application/manifest+json")


def service_worker(request):
    """Served from the site root so it can control every page (a worker may only control paths below its own URL)."""
    path = finders.find("web/sw.js")
    with open(path, "rb") as f:
        resp = HttpResponse(f.read(), content_type="application/javascript")
    resp["Cache-Control"] = "no-cache"
    resp["Service-Worker-Allowed"] = "/"
    return resp


def about(request):
    return render(request, "web/about.html", {"nav": "about"})


FAQ_COUNT = 10  # page.faq.<n>.q / page.faq.<n>.a in core/i18n/strings/pages.py


def faq(request):
    return render(request, "web/faq.html", {"nav": "faq", "faq_ids": range(1, FAQ_COUNT + 1)})


def contact(request):
    lang = i18n.request_lang(request)
    ctx = {"nav": "contact", "form": {}, "error": "", "sent": False}
    if request.method == "POST":
        d = request.POST
        ctx["form"] = {k: d.get(k, "") for k in ("name", "email", "subject", "message")}
        if d.get("website"):  # honeypot
            ctx["sent"] = True
        elif len(d.get("name", "").strip()) < 2 or "@" not in d.get("email", "") or len(d.get("message", "").strip()) < 10:
            ctx["error"] = i18n.tr("err.contact_invalid", lang)
        else:
            ContactMessage.objects.create(name=d["name"].strip()[:120], email=d["email"].strip()[:254], subject=d.get("subject", "")[:160], message=d["message"].strip()[:2000])
            ctx["sent"], ctx["form"] = True, {}
    return render(request, "web/contact.html", ctx)


@staff_required
@ensure_csrf_cookie
def officer_desk(request):
    return render(request, "web/officer_desk.html", {"nav": "desk"})


@staff_required
@ensure_csrf_cookie
def officer_case(request, ref):
    if not REF_RE.fullmatch(ref):
        raise Http404("Not a reference number")
    return render(request, "web/officer_case.html", {"ref": ref.upper(), "nav": "desk"})


@staff_required(wide=True)
def traces(request):
    """AI activity: every agent run, for supervisors and administrators. Not public in v4."""
    return render(request, "web/traces.html", {"nav": "ai"})


@staff_required(wide=True)
def trace_detail(request, trace_id):
    return render(request, "web/trace_detail.html", {"trace_id": trace_id, "nav": "ai"})


def not_found(request, exception=None):
    return render(request, "web/404.html", status=404)


def photo(request, token):
    """Photo bytes. The random token is the key, and the request must come from someone who may see the complaint:
    its own citizen, or staff of its department. (Complaints filed without an account stay reachable by token, as before.)"""
    att = get_object_or_404(Attachment.objects.select_related("grievance"), token=token)
    g = att.grievance
    if g.citizen_id:
        from api.permissions import Access  # local import: api imports web helpers

        user = request.user if request.user.is_authenticated else None
        if user is None:
            raise Http404("Photo not found")
        mine = user.pk == g.citizen_id
        if not mine and not (Access.for_user(user).can_see(g)):
            raise Http404("Photo not found")
    elif is_demo_user(request.user) and g.channel != DEMO_CHANNEL:
        raise Http404("Photo not found")
    if att.remote_url:
        return redirect(att.remote_url)
    data = media.read_bytes(att)
    if not data:
        raise Http404("Photo not found")
    resp = HttpResponse(data, content_type="image/jpeg")
    resp["X-Content-Type-Options"] = "nosniff"
    resp["Cache-Control"] = "private, max-age=3600"
    resp["Content-Security-Policy"] = "default-src 'none'; sandbox"
    resp["Referrer-Policy"] = "no-referrer"
    resp["X-Robots-Tag"] = "noindex"
    return resp
