import asyncio
import base64
import io
import os

from openai import AsyncOpenAI, BadRequestError
from PIL import Image, ImageDraw, ImageFont, ImageOps


class Rejected(Exception):
    """The provider refused the photo or prompt on content grounds."""


MODEL = os.getenv("IMAGE_MODEL", "gpt-image-2.6-flare")


async def openai_edit(photo: bytes, prompt: str) -> bytes:
    # Two attempts must finish inside Vercel's 300-second function limit.
    async with AsyncOpenAI(timeout=140, max_retries=1) as client:
        try:
            result = await client.images.edit(
                model=MODEL,
                image=("photo.jpg", photo, "image/jpeg"),
                prompt=prompt,
                size="auto",
                quality=os.getenv("IMAGE_QUALITY", "low"),
                output_format="jpeg",
                output_compression=92,
            )
        except BadRequestError as e:
            if e.code == "moderation_blocked":
                raise Rejected from e
            raise
    return base64.b64decode(result.data[0].b64_json)


async def paper_edit(photo: bytes, prompt: str) -> bytes:
    await asyncio.sleep(2)
    img = ImageOps.colorize(ImageOps.grayscale(Image.open(io.BytesIO(photo))), "#3d1fff", "#dcff1f")
    ImageDraw.Draw(img).text(
        (img.width / 2, img.height / 2), "PAPER\nLARP", anchor="mm", align="center",
        font=ImageFont.load_default(img.width // 6), fill="white", stroke_width=6, stroke_fill="black",
    )
    out = io.BytesIO()
    img.save(out, "JPEG")
    return out.getvalue()


PROVIDERS = {"openai": openai_edit}


async def edit(photo: bytes, prompt: str, live: bool) -> bytes:
    """Return the edited photo as JPEG bytes. Raises Rejected on a content refusal."""
    if not live:
        return await paper_edit(photo, prompt)
    return await PROVIDERS[os.getenv("IMAGE_PROVIDER", "openai")](photo, prompt)
