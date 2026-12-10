"""Sign in, sign up, mobile verification and sign out.

Citizens register themselves with a name, mobile number, e-mail and password, then confirm the mobile number with a one-time
code. Officers and supervisors never register: an administrator creates their accounts and they use the separate staff sign-in.
"""
from __future__ import annotations

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from agents import actions, channels
from core import i18n

from . import otp, throttle
from .access import citizen_required
from .models import OtpChallenge, Profile, Role, profile_of

User = get_user_model()


def _client_ip(request) -> str:
    """X-Forwarded-For is only believed behind a proxy we trust (Vercel); otherwise anyone could pick their own address."""
    fwd = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if fwd and settings.NIVARAN.get("TRUST_PROXY"):
        return fwd.split(",")[0].strip() or "?"
    return request.META.get("REMOTE_ADDR", "") or "?"


def _safe_next(request) -> str:
    nxt = request.POST.get("next") or request.GET.get("next") or ""
    return nxt if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}) else ""


def _landing(user, nxt: str) -> str:
    p = profile_of(user)
    if p and p.is_staff_role:
        return nxt if nxt.startswith("/officer/") else reverse("officer_desk")
    return nxt if nxt and not nxt.startswith("/officer/") else reverse("my")


def _find_user(identifier: str):
    """A citizen may sign in with the e-mail or the mobile number they registered."""
    identifier = (identifier or "").strip()
    phone = channels.normalise_in_phone(identifier) if "@" not in identifier else None
    if phone:
        profile = Profile.objects.filter(phone=phone).select_related("user").first()
        return profile.user.get_username() if profile else identifier
    return identifier.lower()


def _sign_in(request, *, staff: bool):
    lang = i18n.request_lang(request)
    nxt, error, ident = _safe_next(request), "", ""
    template = "web/staff_login.html" if staff else "web/login.html"
    if request.user.is_authenticated and request.method == "GET":
        p = profile_of(request.user)
        if bool(p and p.is_staff_role) == staff:
            return redirect(_landing(request.user, nxt))
    if request.method == "POST":
        ident = request.POST.get("email", "").strip()
        username = _find_user(ident)
        ip = _client_ip(request)
        if throttle.is_locked(ip, username):
            error = i18n.tr("err.too_many_attempts", lang)
        else:
            user = authenticate(request, username=username, password=request.POST.get("password", ""))
            if user is not None and user.is_active:
                p = profile_of(user)
                if bool(p and p.is_staff_role) != staff:
                    # right password, wrong door: say where to go instead of pretending the password is wrong
                    error = i18n.tr("err.use_staff_login" if (p and p.is_staff_role) else "err.use_citizen_login", lang)
                else:
                    throttle.register_success(ip, username)
                    login(request, user)
                    if p and p.language in i18n.LANGS and not request.COOKIES.get(i18n.LANG_COOKIE):
                        request._nv_lang = p.language
                    resp = redirect(_landing(user, nxt))
                    if p and p.language in i18n.LANGS:
                        resp.set_cookie(i18n.LANG_COOKIE, p.language, max_age=365 * 86400, samesite="Lax")
                    return resp
            else:
                throttle.register_failure(ip, username)
                error = i18n.tr("err.bad_credentials", lang)
    return render(request, template, {"error": error, "next": nxt, "ident": ident, "nav": "account"})


def login_view(request):
    return _sign_in(request, staff=False)


def staff_login_view(request):
    return _sign_in(request, staff=True)


@require_POST
def demo_login_view(request):
    """Start a session for one of the seeded demo accounts; credentials are never sent to the browser."""
    if not settings.NIVARAN.get("DEMO_LOGIN_ENABLED"):
        raise Http404

    demo_accounts = {
        "citizen": ("demo.citizen.01@nivaran.demo", Role.CITIZEN, None),
        "water": ("demo.officer.water@nivaran.demo", Role.OFFICER, "Water Supply"),
        "works": ("demo.officer.works@nivaran.demo", Role.OFFICER, "Public Works"),
        "supervisor": ("demo.supervisor.01@nivaran.demo", Role.SUPERVISOR, None),
    }
    account = demo_accounts.get(request.POST.get("account", ""))
    if account is None:
        raise Http404

    username, expected_role, department_hint = account
    user = User.objects.filter(username=username, is_active=True, is_staff=False, is_superuser=False).select_related(
        "profile", "profile__department",
    ).first()
    if not user or user.profile.role != expected_role:
        raise Http404
    if department_hint and (not user.profile.department or department_hint.lower() not in user.profile.department.name.lower()):
        raise Http404

    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    return redirect("my" if expected_role == Role.CITIZEN else "officer_desk")


def signup_view(request):
    lang = i18n.request_lang(request)
    if request.user.is_authenticated:
        return redirect(_landing(request.user, ""))
    form = {"name": "", "email": "", "phone": "", "language": lang}
    errors: list[str] = []
    if request.method == "POST":
        d = request.POST
        name, email = d.get("name", "").strip(), d.get("email", "").strip().lower()
        phone = channels.normalise_in_phone(d.get("phone", ""))
        pw, pw2 = d.get("password", ""), d.get("password2", "")
        ulang = i18n.normalise(d.get("language"))
        form = {"name": name, "email": email, "phone": d.get("phone", "").strip(), "language": ulang}
        T = lambda k, **kw: i18n.tr(k, lang, **kw)  # noqa: E731
        if len(name) < 2:
            errors.append(T("err.name_short"))
        try:
            validate_email(email)
        except ValidationError:
            errors.append(T("err.email_invalid"))
        else:
            if User.objects.filter(username=email).exists():
                errors.append(T("err.email_taken"))
        if not phone:
            errors.append(T("err.phone_invalid"))
        elif Profile.objects.filter(phone=phone).exists():
            errors.append(T("err.phone_taken"))
        if pw != pw2:
            errors.append(T("err.password_mismatch"))
        else:
            try:
                validate_password(pw, user=User(username=email, first_name=name, email=email))
            except ValidationError:
                errors.append(T("err.password_weak"))
        if not d.get("consent"):
            errors.append(T("err.consent_needed"))
        if not errors:
            try:
                with transaction.atomic():
                    user = User.objects.create_user(username=email, email=email, password=pw, first_name=name[:150])
                    Profile.objects.filter(user=user).update(role=Role.CITIZEN, language=ulang, phone=phone, consent_at=timezone.now())
            except IntegrityError:
                errors.append(T("err.phone_taken"))
            else:
                user = User.objects.get(pk=user.pk)
                login(request, user)
                actions.audit(action="citizen_registered", target=user.get_username()[:40], actor="CITIZEN", tool="accounts.signup",
                              reasoning="New citizen account; mobile number not yet verified")
                _send_codes(request, user)
                resp = redirect("verify")
                resp.set_cookie(i18n.LANG_COOKIE, ulang, max_age=365 * 86400, samesite="Lax")
                return resp
    return render(request, "web/signup.html", {"errors": errors, "form": form, "nav": "account"})


def _send_codes(request, user, channels_to_send=(OtpChallenge.SMS, OtpChallenge.EMAIL)) -> dict:
    """Send codes; remember demo codes in the session so the verify page can show them once. Returns {channel: error_code}."""
    problems: dict[str, str] = {}
    for ch in channels_to_send:
        try:
            _, shown = otp.issue(user, ch)
        except otp.OtpError as exc:
            problems[ch] = exc.code
            continue
        if shown:
            request.session[f"otp_demo_{ch}"] = shown
    return problems


@citizen_required
def verify_view(request):
    lang = i18n.request_lang(request)
    p = profile_of(request.user)
    problems: dict[str, str] = {}
    ok = ""
    if request.method == "POST":
        channel = request.POST.get("channel", "")
        action = request.POST.get("action", "check")
        if channel not in (OtpChallenge.SMS, OtpChallenge.EMAIL):
            return redirect("verify")
        if action == "send":
            problems = _send_codes(request, request.user, (channel,))
            ok = "" if problems else f"sent_{channel}"
        else:
            try:
                otp.check(request.user, channel, request.POST.get("code", ""))
                request.session.pop(f"otp_demo_{channel}", None)
                actions.audit(action="contact_verified", target=request.user.get_username()[:40], actor="CITIZEN", tool=f"otp.{channel}",
                              reasoning=f"{'Mobile number' if channel == 'sms' else 'E-mail address'} confirmed with a one-time code")
                ok = f"verified_{channel}"
                p = profile_of(request.user)
            except otp.OtpError as exc:
                problems[channel] = exc.code
    demo = {ch: request.session.get(f"otp_demo_{ch}") for ch in (OtpChallenge.SMS, OtpChallenge.EMAIL)}
    return render(request, "web/verify.html", {
        "p": p, "problems": {ch: i18n.tr(f"err.otp_{code}", lang) for ch, code in problems.items()}, "ok": ok, "demo": demo,
        "masked_phone": channels.mask_phone_display(p.phone), "masked_email": actions.mask_email(request.user.email),
        "mode": {"sms": otp.delivery_mode("sms"), "email": otp.delivery_mode("email")}, "nav": "account"})


@require_POST
def logout_view(request):
    staff = bool((p := profile_of(request.user)) and p.is_staff_role)
    logout(request)
    return redirect("officer_login" if staff else "home")
