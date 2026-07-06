from __future__ import annotations

import io
import random
from pathlib import Path

from PIL import Image

from .config import configs
from .http import get_bytes


async def load_image_bytes(image_uri: str | Path) -> bytes:
    if isinstance(image_uri, Path) or not str(image_uri).startswith("http"):
        return Path(image_uri).read_bytes()
    data = await get_bytes(str(image_uri))
    if data is None:
        raise OSError(f"下载图片失败: {image_uri}")
    return data


async def load_image(image_uri: str | Path) -> Image.Image:
    data = await load_image_bytes(image_uri)
    return Image.open(io.BytesIO(data)).convert("RGBA")


def image_to_bytes(image: Image.Image, format_: str = "PNG") -> bytes:
    output = io.BytesIO()
    image.save(output, format=format_)
    return output.getvalue()


def random_noise(image: Image.Image) -> Image.Image:
    if not configs.wiki.image_noise_on:
        return image
    image = image.copy()
    pixels = image.load()
    for _ in range(6):
        x = random.randrange(image.width)
        y = random.randrange(image.height)
        pixels[x, y] = (255, 255, 255, 255)
    return image


def maybe_reduce_image_bytes(data: bytes, max_size: int = 150_000_000) -> bytes:
    if len(data) <= max_size:
        return data
    image = Image.open(io.BytesIO(data)).convert("P", palette=Image.Palette.ADAPTIVE, colors=256)
    return image_to_bytes(image)


async def get_image_piece(image_path: str | Path, width: int, height: int) -> Image.Image:
    image = Image.open(image_path).convert("RGBA")
    while True:
        left = random.randrange(max(image.width - width, 1))
        top = random.randrange(max(image.height - height, 1))
        piece = image.crop((left, top, left + width, top + height))
        pixels = piece.get_flattened_data() if hasattr(piece, "get_flattened_data") else piece.getdata()
        transparent_count = sum(1 for *_, alpha in pixels if alpha == 0)
        if transparent_count < width * height / 2:
            return piece
