"""Where photo bytes are kept: Cloudinary when configured, otherwise the database."""
from __future__ import annotations

import hashlib
import logging
import time
from urllib.parse import urlparse

import requests
from django.conf import settings
from django.urls import reverse

log = logging.getLogger(__name__)


def cloudinary_config() -> dict | None:
    """CLOUDINARY_URL=cloudinary://API_KEY:API_SECRET@CLOUD_NAME, or the three separate variables."""
    cfg = settings.NIVARAN
    url = cfg.get("CLOUDINARY_URL", "")
    if url:
        u = urlparse(url)
        if u.scheme == "cloudinary" and u.username and u.password and u.hostname:
            return {"key": u.username, "secret": u.password, "cloud": u.hostname}
    if cfg.get("CLOUDINARY_CLOUD_NAME") and cfg.get("CLOUDINARY_API_KEY") and cfg.get("CLOUDINARY_API_SECRET"):
        return {"key": cfg["CLOUDINARY_API_KEY"], "secret": cfg["CLOUDINARY_API_SECRET"], "cloud": cfg["CLOUDINARY_CLOUD_NAME"]}
    return None


def sign(params: dict, secret: str) -> str:
    """Cloudinary signature: SHA-1 over the sorted 'k=v' pairs joined by '&', with the API secret appended."""
    to_sign = "&".join(f"{k}={v}" for k, v in sorted(params.items()) if v not in ("", None))
    return hashlib.sha1((to_sign + secret).encode()).hexdigest()  # noqa: S324 - required by Cloudinary


def store(att, jpeg: bytes) -> str:
    """Save the bytes for `att`. Returns 'cloudinary' or 'database'. Never raises: any upload failure falls back to the database."""
    cfg = cloudinary_config()
    if cfg:
        try:
            ts = str(int(time.time()))
            public_id = f"nivaran/{att.token}"
            signed = {"public_id": public_id, "timestamp": ts}
            r = requests.post(f"https://api.cloudinary.com/v1_1/{cfg['cloud']}/image/upload",
                              data={**signed, "api_key": cfg["key"], "signature": sign(signed, cfg["secret"])},
                              files={"file": ("photo.jpg", jpeg, "image/jpeg")}, timeout=15)
            if r.status_code == 200:
                body = r.json()
                att.remote_url, att.remote_id, att.data = body["secure_url"], body["public_id"], None
                return "cloudinary"
            log.warning("cloudinary rejected the upload: HTTP %s", r.status_code)
        except Exception as exc:
            log.warning("cloudinary upload failed: %s", type(exc).__name__)
    att.data = jpeg
    return "database"


def url_for(att) -> str:
    return att.remote_url or reverse("photo", args=[att.token])


def read_bytes(att) -> bytes | None:
    if att.data:
        return bytes(att.data)
    if att.remote_url:
        try:
            r = requests.get(att.remote_url, timeout=10)
            return r.content if r.status_code == 200 else None
        except Exception:
            return None
    return None
