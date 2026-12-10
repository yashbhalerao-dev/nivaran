"""Content-Security-Policy with a per-request nonce, plus a Permissions-Policy.

Scripts run only if they come from this site or carry the request's nonce, so an injected <script> does nothing.
Styles keep 'unsafe-inline' because the UI sets small inline style attributes (widths of bars); that is a much smaller risk.
The Django admin is left out because it ships its own inline scripts.
"""
import secrets



class SecurityHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.csp_nonce = secrets.token_urlsafe(16)
        response = self.get_response(request)
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(self), geolocation=(self), payment=(), usb=()")
        response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        if not request.path.startswith("/admin/") and "Content-Security-Policy" not in response.headers:  # a view may set a stricter one
            images = ["'self'", "data:", "blob:", "https://tile.openstreetmap.org", "https://*.tile.openstreetmap.org", "https://res.cloudinary.com"]
            response.headers["Content-Security-Policy"] = "; ".join([
                "default-src 'self'",
                f"script-src 'self' 'nonce-{request.csp_nonce}'",
                "style-src 'self' 'unsafe-inline'",
                "img-src " + " ".join(images),
                "font-src 'self'",
                "connect-src 'self'",
                "media-src 'self' blob:",
                "object-src 'none'",
                "base-uri 'self'",
                "form-action 'self'",
                "frame-ancestors 'none'",
            ])
        return response
