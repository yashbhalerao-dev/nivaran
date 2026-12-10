"""Who may open which page. The checks run on the server for every request; hiding a link is never the protection.

* citizen pages   - a signed-in citizen; staff are sent to their own dashboard, visitors to the sign-in page
* officer pages   - staff roles only; a citizen gets a clear 403, a visitor goes to the staff sign-in page
* supervisor pages - supervisors and administrators (every department, the AI activity log)
"""
from __future__ import annotations

from functools import wraps
from urllib.parse import urlencode

from django.shortcuts import redirect, render
from django.urls import reverse

from .models import profile_of


def _to(name: str, request) -> str:
    return f"{reverse(name)}?{urlencode({'next': request.get_full_path()})}"


def citizen_required(view=None, *, verified: bool = False):
    """A signed-in citizen. With verified=True the mobile number must also be confirmed (else: the verify page)."""

    def deco(fn):
        @wraps(fn)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect(_to("login", request))
            p = profile_of(request.user)
            if p and p.is_staff_role:
                return redirect("officer_desk")
            if verified and not (p and p.phone_verified):
                return redirect("verify")
            return fn(request, *args, **kwargs)

        return wrapper

    return deco(view) if callable(view) else deco


def staff_required(view=None, *, wide: bool = False):
    def deco(fn):
        @wraps(fn)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect(_to("officer_login", request))
            p = profile_of(request.user)
            if not (p and p.is_staff_role) or (wide and not p.sees_all_departments):
                return render(request, "web/forbidden.html", {"wide": wide}, status=403)
            return fn(request, *args, **kwargs)

        return wrapper

    return deco(view) if callable(view) else deco


def public_only(view):
    """Pages meant for visitors and citizens (home, help). Staff are sent to the officer dashboard."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        p = profile_of(request.user) if request.user.is_authenticated else None
        if p and p.is_staff_role:
            return redirect("officer_desk")
        return view(request, *args, **kwargs)

    return wrapper
