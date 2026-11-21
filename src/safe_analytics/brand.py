"""Marca do Safe Analytics, desenhada por codigo para funcionar sem arquivos externos."""

from __future__ import annotations

import io
from functools import lru_cache

from PIL import Image, ImageDraw

NAME = "Safe Analytics"
NAVY = "#0f2747"
BLUE = "#1c5cab"
CYAN = "#22b8cf"
WHITE = "#ffffff"
SIGNATURE = "Gerado com Safe Analytics"
_BARS = ((29, 57, 11, 17), (44.5, 45, 11, 29), (60, 31, 11, 43))


def _bezier(p0, p1, p2, p3, steps=48):
    points = []
    for index in range(1, steps + 1):
        t = index / steps
        u = 1 - t
        points.append((
            u**3 * p0[0] + 3 * u**2 * t * p1[0] + 3 * u * t**2 * p2[0] + t**3 * p3[0],
            u**3 * p0[1] + 3 * u**2 * t * p1[1] + 3 * u * t**2 * p2[1] + t**3 * p3[1],
        ))
    return points


def _shield() -> list[tuple[float, float]]:
    points = [(50, 4), (88, 16), (88, 48)]
    points += _bezier((88, 48), (88, 72), (71, 88), (50, 96))
    points += _bezier((50, 96), (29, 88), (12, 72), (12, 48))
    points.append((12, 16))
    return points


@lru_cache(maxsize=4)
def mark_png(size: int = 256, on_dark: bool = False) -> bytes:
    """Escudo com barras ascendentes. A versao on_dark serve para fundos escuros."""
    scale = size * 4 / 100
    image = Image.new("RGBA", (size * 4, size * 4), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    shield, bars = (WHITE, NAVY) if on_dark else (NAVY, WHITE)
    draw.polygon([(x * scale, y * scale) for x, y in _shield()], fill=shield)
    for index, (x, y, width, height) in enumerate(_BARS):
        color = CYAN if index == 2 else bars
        draw.rounded_rectangle((x * scale, y * scale, (x + width) * scale, (y + height) * scale), radius=2 * scale, fill=color)
    buffer = io.BytesIO()
    image.resize((size, size), Image.Resampling.LANCZOS).save(buffer, "PNG")
    return buffer.getvalue()
