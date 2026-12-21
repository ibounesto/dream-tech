from datetime import timedelta
from hashlib import sha256
from io import BytesIO

from django import forms
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from PIL import Image, ImageOps

from .models import RequestQuota


class SafeImageField(forms.ImageField):
    MAX_BYTES = 5 * 1024 * 1024
    MAX_PIXELS = 16_000_000

    def to_python(self, data):
        if data and data.size > self.MAX_BYTES:
            raise forms.ValidationError("L’image doit peser au maximum 5 Mo.")
        return super().to_python(data)

    def clean(self, data, initial=None):
        upload = super().clean(data, initial)
        if not data or not upload:
            return upload
        try:
            with Image.open(upload) as image:
                if image.format not in {"JPEG", "PNG", "WEBP"}:
                    raise forms.ValidationError("Utilise une image JPEG, PNG ou WebP.")
                if image.width * image.height > self.MAX_PIXELS or getattr(image, "is_animated", False):
                    raise forms.ValidationError("Choisis une image fixe de 16 mégapixels maximum.")
                normalized = ImageOps.exif_transpose(image).convert("RGBA")
                # Encode only decoded pixels, including no EXIF, ICC, or trailing bytes.
                normalized.info.clear()
                buffer = BytesIO()
                normalized.save(buffer, "WEBP", quality=86)
        except (OSError, ValueError, Image.DecompressionBombError) as error:
            raise forms.ValidationError("Impossible de lire cette image.") from error
        return SimpleUploadedFile("image.webp", buffer.getvalue(), content_type="image/webp")


class RequestQuotaMiddleware:
    WINDOW = 600
    LIMITS = {
        "account_login": 20,
        "admin:login": 20,
        "account_signup": 12,
        "account_reset_password": 10,
        "checkout": 20,
    }

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        route = request.resolver_match.view_name
        limit = self.LIMITS.get(route)
        if request.method != "POST" or limit is None:
            return None
        now = timezone.now()
        # Use the connection address. Client-provided forwarding headers are untrusted.
        address = request.META.get("REMOTE_ADDR") or "unknown"
        key = sha256(f"{route}:{address}".encode()).hexdigest()
        with transaction.atomic():
            quota, _ = RequestQuota.objects.select_for_update().get_or_create(
                key=key, defaults={"expires_at": now + timedelta(seconds=self.WINDOW)},
            )
            if quota.expires_at <= now:
                quota.expires_at = now + timedelta(seconds=self.WINDOW)
                quota.count = 0
            if quota.count >= limit:
                remaining = max(1, int((quota.expires_at - now).total_seconds()) + 1)
                return HttpResponse(
                    "Trop de demandes. Réessaie dans quelques minutes.", status=429,
                    content_type="text/plain; charset=utf-8",
                    headers={"Retry-After": str(remaining), "Cache-Control": "no-store"},
                )
            quota.count += 1
            quota.save(update_fields=["count", "expires_at"])
        return None
