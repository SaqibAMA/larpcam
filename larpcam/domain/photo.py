import io

from PIL import Image, ImageOps

from larpcam.domain.exceptions import BadPhoto

MAX_PIXELS = 12_000_000
MIN_SIDE = 256
MAX_ASPECT = 3
SEND_SIDE = 1024


def clean_photo(raw: bytes) -> bytes:
    """Return an upright JPEG, at most SEND_SIDE px a side, with EXIF (including GPS) removed."""
    try:
        img = Image.open(io.BytesIO(raw), formats=["JPEG", "PNG", "WEBP"])
        if img.width * img.height > MAX_PIXELS:
            raise BadPhoto("That photo is enormous. Try one under 12 megapixels.")
        if min(img.size) < MIN_SIDE:
            raise BadPhoto(f"That photo is tiny. It needs to be at least {MIN_SIDE}px on each side.")
        if max(img.size) > MAX_ASPECT * min(img.size):
            raise BadPhoto("That photo is too long and thin. Crop it and try again.")
        img = ImageOps.exif_transpose(img).convert("RGB")
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as e:
        raise BadPhoto("Couldn't read that photo. Try a JPG, PNG or WebP.") from e
    img.thumbnail((SEND_SIDE, SEND_SIDE))
    clean = Image.new("RGB", img.size)
    clean.paste(img)
    out = io.BytesIO()
    clean.save(out, "JPEG", quality=90)
    return out.getvalue()
