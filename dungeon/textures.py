"""Pixel texture generation and texture drawing helpers."""

from typing import Callable

import arcade
from PIL import Image, ImageDraw

TEX = {}


def _px(fn: Callable[[ImageDraw.ImageDraw], None], flip: bool = False,
        size: int = 16, scale: int = 4) -> arcade.Texture:
    """Create a nearest-neighbor arcade texture from a PIL drawing callback."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    fn(ImageDraw.Draw(img))
    if flip:
        img = img.transpose(Image.FLIP_LEFT_RIGHT)
    img = img.resize((size * scale, size * scale), Image.NEAREST)
    return arcade.Texture(img)


def build_textures() -> dict[str, arcade.Texture]:
    """Build and cache all game textures."""
    if TEX:
        return TEX

    def coin(d: ImageDraw.ImageDraw) -> None:
        """Implement coin behavior."""
        d.ellipse((2, 1, 13, 14), fill=(250, 200, 60), outline=(150, 95, 20))
        d.rectangle((7, 4, 8, 11), fill=(255, 235, 140))
        d.rectangle((5, 3, 6, 4), fill=(255, 245, 190))

    def cash(d: ImageDraw.ImageDraw) -> None:
        """Implement cash behavior."""
        d.rectangle((1, 6, 13, 13), fill=(60, 140, 80), outline=(25, 80, 45))
        d.rectangle((2, 4, 14, 11), fill=(90, 190, 110), outline=(30, 100, 55))
        d.ellipse((6, 5, 10, 10), fill=(60, 140, 80), outline=(230, 250, 230))
        d.rectangle((3, 5, 3, 5), fill=(230, 250, 230))
        d.rectangle((12, 10, 12, 10), fill=(230, 250, 230))

    def medkit(d: ImageDraw.ImageDraw) -> None:
        """Implement medkit behavior."""
        d.rectangle((1, 4, 14, 13), fill=(238, 240, 242), outline=(60, 62, 75))
        d.rectangle((6, 6, 9, 11), fill=(225, 50, 55))
        d.rectangle((4, 8, 11, 9), fill=(225, 50, 55))
        d.rectangle((5, 2, 10, 4), outline=(60, 62, 75))

    def key(d: ImageDraw.ImageDraw) -> None:
        """Implement key behavior."""
        d.ellipse((1, 4, 8, 11), outline=(250, 220, 80), width=2)
        d.rectangle((8, 7, 15, 8), fill=(250, 220, 80))
        d.rectangle((12, 9, 13, 11), fill=(250, 220, 80))
        d.rectangle((15, 9, 15, 10), fill=(250, 220, 80))

    def grenade(body: tuple[int, int, int],
                line: tuple[int, int, int]) -> Callable[[ImageDraw.ImageDraw], None]:
        """Implement grenade behavior."""
        def f(d: ImageDraw.ImageDraw) -> None:
            """Implement f behavior."""
            d.ellipse((3, 5, 12, 14), fill=body, outline=line)
            d.rectangle((6, 2, 9, 5), fill=(120, 124, 138), outline=(50, 50, 60))
            d.rectangle((9, 2, 13, 3), fill=(190, 192, 205))
            d.line((4, 9, 11, 9), fill=line)
            d.line((7, 6, 7, 13), fill=line)

        return f

    def player(d: ImageDraw.ImageDraw) -> None:
        """Implement player behavior."""
        d.rectangle((5, 13, 7, 15), fill=(40, 45, 80))
        d.rectangle((9, 13, 11, 15), fill=(40, 45, 80))
        d.rectangle((3, 6, 12, 13), fill=(70, 140, 230), outline=(25, 55, 130))
        d.rectangle((4, 8, 11, 9), fill=(110, 180, 250))
        d.rectangle((4, 0, 11, 6), fill=(240, 205, 165), outline=(110, 70, 40))
        d.rectangle((3, 0, 12, 3), fill=(175, 185, 205), outline=(70, 75, 95))
        d.rectangle((9, 4, 9, 5), fill=(20, 20, 30))
        d.rectangle((13, 8, 15, 9), fill=(215, 220, 232))

    def guard(d: ImageDraw.ImageDraw) -> None:
        """Implement guard behavior."""
        d.rectangle((5, 13, 7, 15), fill=(50, 30, 30))
        d.rectangle((9, 13, 11, 15), fill=(50, 30, 30))
        d.rectangle((3, 6, 12, 13), fill=(200, 65, 65), outline=(100, 25, 25))
        d.rectangle((4, 9, 11, 10), fill=(235, 120, 120))
        d.rectangle((3, 0, 12, 6), fill=(70, 72, 90), outline=(30, 30, 45))
        d.rectangle((8, 3, 11, 4), fill=(255, 220, 90))
        d.rectangle((11, 8, 15, 9), fill=(40, 40, 50))
        d.rectangle((11, 10, 12, 11), fill=(40, 40, 50))

    TEX["coin"] = _px(coin)
    TEX["cash"] = _px(cash)
    TEX["medkit"] = _px(medkit)
    TEX["key"] = _px(key)
    TEX["frag"] = _px(grenade((70, 120, 70), (25, 55, 25)))
    TEX["smoke"] = _px(grenade((150, 155, 170), (70, 72, 85)))
    TEX["flash"] = _px(grenade((245, 235, 160), (150, 130, 40)))

    def chest_closed(d: ImageDraw.ImageDraw) -> None:
        """Implement chest_closed behavior."""
        d.rectangle((1, 5, 14, 14), fill=(130, 82, 38), outline=(55, 32, 16))
        d.rectangle((1, 3, 14, 6), fill=(165, 108, 48), outline=(55, 32, 16))
        d.rectangle((7, 6, 8, 11), fill=(230, 190, 70))
        d.rectangle((6, 8, 9, 9), fill=(255, 225, 120))

    def chest_open(d: ImageDraw.ImageDraw) -> None:
        """Implement chest_open behavior."""
        d.rectangle((1, 6, 14, 14), fill=(115, 70, 32), outline=(55, 32, 16))
        d.rectangle((1, 1, 14, 6), fill=(155, 100, 45), outline=(55, 32, 16))
        d.rectangle((3, 5, 12, 7), fill=(35, 20, 12))
        d.rectangle((7, 8, 8, 11), fill=(230, 190, 70))

    TEX["chest"] = _px(chest_closed)
    TEX["chest_open"] = _px(chest_open)
    TEX["player_r"] = _px(player)
    TEX["player_l"] = _px(player, flip=True)
    TEX["guard_r"] = _px(guard)
    TEX["guard_l"] = _px(guard, flip=True)
    return TEX


def draw_tex(name: str, x: float, y: float, w: float, h: float,
             angle: float = 0.0) -> None:
    """Draw a cached texture by name."""
    arcade.draw_texture_rect(TEX[name], arcade.XYWH(x, y, w, h), angle=angle, pixelated=True)
