import asyncio
import base64
import io

from openai import AsyncOpenAI, BadRequestError
from PIL import Image, ImageDraw, ImageFont, ImageOps

from larpcam import config
from larpcam.service_layer.ports import ImageRefused


class OpenAIImages:
    live = True
    model = config.IMAGE_MODEL

    async def edit(self, photo: bytes, prompt: str) -> bytes:
        # Two attempts must finish inside Vercel's 300-second function limit.
        async with AsyncOpenAI(timeout=140, max_retries=1) as client:
            try:
                result = await client.images.edit(
                    model=self.model,
                    image=("photo.jpg", photo, "image/jpeg"),
                    prompt=prompt,
                    size="auto",
                    quality=config.IMAGE_QUALITY,
                    output_format="jpeg",
                    output_compression=92,
                )
            except BadRequestError as e:
                if e.code == "moderation_blocked":
                    raise ImageRefused from e
                raise
        return base64.b64decode(result.data[0].b64_json)


class PaperImages:
    live = False
    model = None

    async def edit(self, photo: bytes, prompt: str) -> bytes:
        await asyncio.sleep(2)
        img = ImageOps.colorize(ImageOps.grayscale(Image.open(io.BytesIO(photo))), "#3d1fff", "#dcff1f")
        ImageDraw.Draw(img).text(
            (img.width / 2, img.height / 2), "PAPER\nLARP", anchor="mm", align="center",
            font=ImageFont.load_default(img.width // 6), fill="white", stroke_width=6, stroke_fill="black",
        )
        out = io.BytesIO()
        img.save(out, "JPEG")
        return out.getvalue()


PROVIDERS = {"openai": OpenAIImages}
