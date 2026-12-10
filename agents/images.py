"""Photo intake: validate, strip metadata, shrink, fingerprint.

Whatever the citizen uploads is decoded and re-encoded as a plain JPEG. That removes EXIF (GPS position, device,
time), kills anything hidden in the container, and keeps stored photos small. Only JPEG, PNG and WebP are accepted,
and the type is decided by decoding the bytes, never by the file name or the browser's claim.
"""
from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass

from PIL import Image, ImageOps, ImageStat, UnidentifiedImageError

MAX_UPLOAD_BYTES = 4 * 1024 * 1024  # serverless hosts cap request bodies near 4.5 MB; the browser shrinks photos before sending
MAX_SIDE = 1600
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
Image.MAX_IMAGE_PIXELS = 36_000_000  # larger than ~6000x6000 is refused (decompression-bomb guard)


class ImageRejected(ValueError):
    """``key`` is a catalogue key (err.photo_*) so the page can show the reason in the reader's language; str() is the English text."""

    def __init__(self, key: str, **params):
        from core import i18n

        super().__init__(i18n.tr(key, "en", **params))
        self.key, self.params = key, params


@dataclass
class Processed:
    jpeg: bytes
    width: int
    height: int
    sha256: str
    dhash: str
    meta: dict | None = None  # what the original file said about itself, read before the metadata was removed (staff-only signals)


# Phrases that appear in the metadata of images made by AI tools. IPTC "trainedAlgorithmicMedia" is the standard marker; the
# names catch tools that write their own text chunks. Absence proves nothing: anyone can remove metadata.
AI_MARKERS = (b"trainedalgorithmicmedia", b"compositewithtrainedalgorithmicmedia", b"midjourney", b"dall-e", b"dall\xc2\xb7e", b"stable diffusion",
              b"adobe firefly", b"synthid", b"made with ai", b"ai generated", b"ai-generated")
AI_PNG_KEYS = {"parameters", "prompt", "workflow", "sd-metadata", "invokeai_metadata"}


def _clean(value, limit: int = 60) -> str:
    return "".join(ch for ch in str(value) if ch.isprintable()).strip()[:limit]


def _gps_decimal(gps: dict) -> list[float] | None:
    try:
        def deg(v, ref):
            d, m, s = (float(x) for x in v)
            out = d + m / 60 + s / 3600
            return -out if ref in ("S", "W") else out
        lat, lng = deg(gps[2], gps[1]), deg(gps[4], gps[3])
        return [round(lat, 5), round(lng, 5)] if -90 <= lat <= 90 and -180 <= lng <= 180 else None
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return None


def read_meta(raw: bytes, im: Image.Image, fmt: str | None) -> dict:
    """Camera details, capture time, GPS and AI-tool markers found in the original upload."""
    meta: dict = {"format": fmt, "camera": "", "software": "", "taken_at": "", "gps": None, "has_exif": False, "ai_markers": [], "content_credentials": False}
    try:
        exif = im.getexif()
        meta["has_exif"] = bool(exif)
        make, model = _clean(exif.get(271, "")), _clean(exif.get(272, ""))
        meta["camera"] = f"{make} {model}".strip() if (make or model) else ""
        meta["software"] = _clean(exif.get(305, ""))
        sub = exif.get_ifd(0x8769) if exif else {}
        taken = sub.get(36867) or exif.get(306) or ""
        meta["taken_at"] = _clean(taken, 19)
        gps = exif.get_ifd(0x8825) if exif else {}
        if gps:
            meta["gps"] = _gps_decimal(gps)
    except Exception:  # damaged metadata must never block an upload
        pass
    low = raw[:2_000_000].lower()
    found = sorted({m.decode("latin-1").strip() for m in AI_MARKERS if m in low})
    for key in (im.info or {}):
        if str(key).lower() in AI_PNG_KEYS:
            found.append(f"png:{_clean(key, 20)}")
    sw = meta["software"].lower()
    if any(name in sw for name in ("midjourney", "dall", "stable diffusion", "firefly", "comfyui", "automatic1111")):
        found.append(f"software:{meta['software'][:30]}")
    meta["ai_markers"] = sorted(set(found))[:5]
    meta["content_credentials"] = b"c2pa" in low or b"jumbf" in low
    return meta


def dhash(im: Image.Image) -> str:
    """64-bit difference hash: robust to resizing and mild lighting changes."""
    g = im.convert("L").resize((9, 8), Image.LANCZOS)
    px = list(g.getdata())
    bits = 0
    for row in range(8):
        for col in range(8):
            bits = (bits << 1) | (px[row * 9 + col] > px[row * 9 + col + 1])
    return f"{bits:016x}"


def hamming(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def process(raw: bytes) -> Processed:
    if not raw:
        raise ImageRejected("err.photo_empty")
    if len(raw) > MAX_UPLOAD_BYTES:
        raise ImageRejected("err.photo_big", mb=MAX_UPLOAD_BYTES // (1024 * 1024))
    try:
        im = Image.open(io.BytesIO(raw))
        fmt = im.format
        im.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, SyntaxError, ValueError):
        raise ImageRejected("err.photo_unreadable") from None
    if fmt not in ALLOWED_FORMATS:
        raise ImageRejected("err.photo_format")
    im = ImageOps.exif_transpose(im)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        background = Image.new("RGB", im.size, (255, 255, 255))
        background.paste(im, mask=im.split()[-1])
        im = background
    else:
        im = im.convert("RGB")
    if min(im.size) < 80:
        raise ImageRejected("err.photo_small")
    if max(ImageStat.Stat(im.convert("L")).stddev) < 2.0:
        raise ImageRejected("err.photo_blank")
    meta = read_meta(raw, Image.open(io.BytesIO(raw)), fmt)  # the original file, before it is re-encoded without metadata
    im.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
    out = io.BytesIO()
    im.save(out, "JPEG", quality=82, optimize=True)  # no exif= argument: metadata is not carried over
    jpeg = out.getvalue()
    return Processed(jpeg, im.width, im.height, hashlib.sha256(jpeg).hexdigest(), dhash(im), meta)
