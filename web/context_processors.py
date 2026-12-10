from django.conf import settings

from accounts.models import is_demo_user, profile_of

from core import i18n


def site(request):
    cfg = settings.NIVARAN
    p = profile_of(getattr(request, "user", None))
    lang = i18n.request_lang(request)
    name = ""
    if p:
        name = request.user.get_full_name() or request.user.get_username()
    return {
        "csp_nonce": getattr(request, "csp_nonce", ""),
        "LANG": lang,
        "LANG_CHOICES": [("en", "EN", "English"), ("hi", "हिं", "हिन्दी"), ("mr", "मरा", "मराठी")],
        "I18N_VER": i18n.version(),
        "ME": {
            "authenticated": bool(p), "name": name, "is_staff": bool(p and p.is_staff_role), "role": p.role if p else "",
            "wide": bool(p and p.sees_all_departments),
            "demo": is_demo_user(getattr(request, "user", None)),
            "department": i18n.department_name(p.department, lang) if (p and p.department) else "",
            "phone_verified": bool(p and p.phone_verified), "can_file": bool(p and p.can_file),
        },
        "SITE": {
            "name": cfg["PROJECT_NAME"], "github": cfg["GITHUB_URL"], "live": cfg["LIVE_URL"], "demo": cfg["DEMO_MODE"],
            "demo_login_enabled": cfg.get("DEMO_LOGIN_ENABLED", False),
        },
    }
