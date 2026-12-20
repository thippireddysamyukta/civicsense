"""Image validation, EXIF-safe sanitization, resizing, SHA-256, and perceptual hashing (dHash).

Security pipeline:
1. Enforce byte-size limit BEFORE decoding (prevents memory DoS).
2. Guard against decompression bombs via Image.MAX_IMAGE_PIXELS.
3. Verify actual file format via Pillow (never trust Content-Type or filename extension).
4. Allow JPEG and PNG only.
5. Apply ImageOps.exif_transpose() FIRST so rotated phone photos stay upright.
6. Re-encode cleanly to strip ALL EXIF / GPS / camera metadata.
7. Downscale images exceeding max_edge (default 1600px) while preserving aspect ratio.
8. Compute SHA-256 (exact dedup) and 64-bit difference hash (near-duplicate detection).
"""

import hashlib
import io
import uuid
from dataclasses import dataclass

from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.errors import PayloadTooLargeError, ValidationDomainError

# Decompression bomb guard (~20 megapixels)
Image.MAX_IMAGE_PIXELS = 20_000_000

ALLOWED_FORMATS: dict[str, tuple[str, str]] = {
    "JPEG": ("image/jpeg", ".jpg"),
    "PNG": ("image/png", ".png"),
}


@dataclass(frozen=True)
class SanitizedImage:
    data: bytes
    object_key: str
    mime_type: str
    width: int
    height: int
    size_bytes: int
    sha256: str
    phash: str
    exif_stripped: bool = True


def compute_dhash(img: Image.Image, hash_size: int = 8) -> str:
    """Compute a 64-bit perceptual difference hash (dHash) as a 16-char hex string.

    Works with pure Pillow (zero scipy/imagehash dependency) and is robust to minor
    resizing, JPEG recompression, and slight brightness shifts.
    """
    gray = img.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    if hasattr(gray, "get_flattened_data"):
        pixels = list(gray.get_flattened_data())
    else:
        pixels = list(gray.getdata())
    bits = 0
    width = hash_size + 1
    for row in range(hash_size):
        row_offset = row * width
        for col in range(hash_size):
            bits = (bits << 1) | (
                1 if pixels[row_offset + col] < pixels[row_offset + col + 1] else 0
            )
    return f"{bits:0{hash_size * hash_size // 4}x}"


def hamming_distance_hex(hash_a: str | None, hash_b: str | None) -> int | None:
    """Return Hamming bit distance between two equal-length hex perceptual hashes."""
    if not hash_a or not hash_b or len(hash_a) != len(hash_b):
        return None
    try:
        xor = int(hash_a, 16) ^ int(hash_b, 16)
        return xor.bit_count()
    except ValueError:
        return None


def sanitize_uploaded_image(
    raw_bytes: bytes,
    max_bytes: int,
    max_edge: int = 1600,
    key_prefix: str = "reports",
) -> SanitizedImage:
    """Validate, orient, EXIF-strip, resize, and hash an uploaded JPEG/PNG image."""
    if not raw_bytes:
        raise ValidationDomainError("Uploaded image file is empty.", code="empty_file")

    if len(raw_bytes) > max_bytes:
        max_mb = round(max_bytes / (1024 * 1024), 1)
        raise PayloadTooLargeError(f"Image exceeds the maximum allowed size of {max_mb} MB.")

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            fmt = (img.format or "").upper()
            if fmt not in ALLOWED_FORMATS:
                raise ValidationDomainError(
                    "Unsupported image format. Please upload a JPEG or PNG photo.",
                    code="unsupported_image_format",
                )
            # Load image data fully to catch truncated/corrupt files safely
            img.load()

            # Orient BEFORE stripping EXIF so mobile portrait photos don't flip sideways
            img = ImageOps.exif_transpose(img)

            # Resize large photos while preserving aspect ratio
            if max(img.size) > max_edge:
                img.thumbnail((max_edge, max_edge), Image.Resampling.LANCZOS)

            mime_type, ext = ALLOWED_FORMATS[fmt]
            out_buf = io.BytesIO()

            # Re-encoding from clean pixel buffer strips ALL EXIF/GPS/comment metadata
            if fmt == "JPEG":
                clean_img = img.convert("RGB")
                clean_img.save(out_buf, format="JPEG", quality=85, optimize=True)
            else:
                clean_img = (
                    img.convert("RGBA") if img.mode in ("RGBA", "LA", "P") else img.convert("RGB")
                )
                clean_img.save(out_buf, format="PNG", optimize=True)

            sanitized_bytes = out_buf.getvalue()
            width, height = clean_img.size
            phash = compute_dhash(clean_img)

    except (PayloadTooLargeError, ValidationDomainError):
        raise
    except Image.DecompressionBombError as exc:
        raise ValidationDomainError(
            "Image dimensions are too large to process safely.", code="image_bomb_rejected"
        ) from exc
    except (UnidentifiedImageError, OSError) as exc:
        raise ValidationDomainError(
            "Invalid or corrupted image file. Please upload a valid JPEG or PNG.",
            code="invalid_image",
        ) from exc

    sha256 = hashlib.sha256(sanitized_bytes).hexdigest()
    object_key = f"{key_prefix}/{uuid.uuid4().hex}{ext}"

    return SanitizedImage(
        data=sanitized_bytes,
        object_key=object_key,
        mime_type=mime_type,
        width=width,
        height=height,
        size_bytes=len(sanitized_bytes),
        sha256=sha256,
        phash=phash,
        exif_stripped=True,
    )
