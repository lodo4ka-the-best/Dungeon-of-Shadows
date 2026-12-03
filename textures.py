"""Процедурные текстуры. Генерируются один раз при импорте."""

import random
from PIL import Image, ImageDraw
import arcade
from settings import TILE_SIZE


def _make_floor(size=TILE_SIZE):
    img = Image.new("RGBA", (size, size), (55, 48, 40, 255))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, size - 1, size - 1], outline=(35, 30, 25, 255), width=2)
    for _ in range(40):
        x, y = random.randint(2, size - 3), random.randint(2, size - 3)
        c = random.randint(45, 75)
        d.point((x, y), fill=(c, c - 8, c - 15, 255))
    return arcade.Texture(img, name="floor")


def _make_wall(size=TILE_SIZE):
    img = Image.new("RGBA", (size, size), (95, 90, 85, 255))
    d = ImageDraw.Draw(img)
    bh = 16
    for row in range(size // bh):
        offset = (row % 2) * 16
        y = row * bh
        for x in range(-16, size, 32):
            bx = x + offset
            d.rectangle(
                [bx, y, bx + 30, y + bh - 2],
                fill=(115, 108, 100, 255),
                outline=(60, 55, 50, 255),
            )
    d.rectangle([0, 0, size - 1, size - 1], outline=(50, 45, 40, 255), width=2)
    return arcade.Texture(img, name="wall")


def _make_knight_body(phase):
    """
    Только центральный торс + шлем + плюмаж. БЕЗ плеч — они отдельные.
    phase: 0 = покой, 1..4 = фазы шага (лёгкий bob корпуса).
    Спрайт нарисован "смотрящим вправо".
    """
    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    if phase == 0:
        bob = 0
        plume_sway = 0
    else:
        cycle = [0, 2, 0, -2]
        bob = cycle[phase - 1]
        plume_sway = -bob

    # Торс-круг — тело, здесь будет кастомный хитбокс
    d.ellipse(
        [14 + bob, 14, 50 + bob, 50],
        fill=(120, 130, 145, 255), outline=(70, 80, 95, 255), width=3,
    )
    # Шлем
    d.ellipse(
        [22 + bob, 22, 42 + bob, 42],
        fill=(160, 170, 185, 255), outline=(80, 90, 105, 255), width=2,
    )
    # Забрало смотрит вправо
    d.rectangle([38 + bob, 28, 44 + bob, 36], fill=(20, 20, 30, 255))
    # Плюмаж — слегка отстаёт по фазе
    plume_x = 26 + bob + plume_sway
    d.ellipse(
        [plume_x, 18, plume_x + 10, 30],
        fill=(180, 40, 40, 255), outline=(120, 20, 20, 255),
    )
    return arcade.Texture(img, name=f"knight_body_{phase}")


def _make_enemy():
    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([8, 8, 56, 56], fill=(140, 60, 140, 255), outline=(80, 20, 80, 255), width=3)
    d.ellipse([16, 16, 48, 48], fill=(170, 80, 170, 255))
    d.ellipse([34, 22, 44, 32], fill=(255, 255, 255, 255))
    d.ellipse([37, 24, 42, 30], fill=(0, 0, 0, 255))
    d.ellipse([34, 36, 44, 46], fill=(255, 255, 255, 255))
    d.ellipse([37, 38, 42, 44], fill=(0, 0, 0, 255))
    return arcade.Texture(img, name="enemy")


def _make_slash():
    size = 96
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i in range(6):
        offset = i * 2
        d.arc(
            [8 + offset, 8 + offset, size - 8 - offset, size - 8 - offset],
            start=-45, end=45,
            fill=(255, 240, 180, 200 - i * 30), width=4,
        )
    return arcade.Texture(img, name="slash")


# Кэш
FLOOR_TEX = _make_floor()
WALL_TEX = _make_wall()
KNIGHT_FRAMES = [_make_knight_body(i) for i in range(5)]
KNIGHT_TEX = KNIGHT_FRAMES[0]   # backward-compat
ENEMY_TEX = _make_enemy()
SLASH_TEX = _make_slash()