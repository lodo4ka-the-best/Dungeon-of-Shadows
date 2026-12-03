"""UI: HP-бар, счётчик врагов, подсказки, миникарта, оверлеи."""

import arcade
from settings import (
    SCREEN_WIDTH,
    SCREEN_HEIGHT,
    TILE_SIZE,
    MINIMAP_CELL,
    MINIMAP_MARGIN,
)
from maps import CASTLE_MAP, MAP_WIDTH, MAP_HEIGHT


def draw_hp_bar(player):
    bar_w, bar_h, pad = 320, 26, 20
    cx = pad + bar_w / 2
    cy = SCREEN_HEIGHT - pad - bar_h / 2

    arcade.draw_rect_filled(arcade.XYWH(cx, cy, bar_w, bar_h), (60, 20, 20))
    hp_ratio = max(0.0, player.health / player.max_health)
    if hp_ratio > 0:
        arcade.draw_rect_filled(
            arcade.XYWH(pad + bar_w * hp_ratio / 2, cy, bar_w * hp_ratio, bar_h),
            (200, 50, 50),
        )
    arcade.draw_rect_outline(arcade.XYWH(cx, cy, bar_w, bar_h), (255, 255, 255), 2)
    arcade.draw_text(
        f"HP: {int(player.health)} / {player.max_health}",
        cx, cy, arcade.color.WHITE, 14,
        anchor_x="center", anchor_y="center", bold=True,
    )


def draw_enemies_left(count: int):
    pad = 20
    bar_h = 26
    arcade.draw_text(
        f"Врагов осталось: {count}",
        pad, SCREEN_HEIGHT - pad - bar_h - 26,
        arcade.color.WHITE, 16,
    )


def draw_hints(text: str):
    arcade.draw_text(text, 20, 20, arcade.color.LIGHT_GRAY, 14)


def draw_minimap(player, enemies):
    cell = MINIMAP_CELL
    mm_w = MAP_WIDTH * cell
    mm_h = MAP_HEIGHT * cell
    ox = SCREEN_WIDTH - mm_w - MINIMAP_MARGIN
    oy = SCREEN_HEIGHT - mm_h - MINIMAP_MARGIN

    arcade.draw_rect_filled(
        arcade.XYWH(ox + mm_w / 2, oy + mm_h / 2, mm_w, mm_h),
        (10, 10, 15, 200),
    )
    arcade.draw_rect_outline(
        arcade.XYWH(ox + mm_w / 2, oy + mm_h / 2, mm_w, mm_h),
        (180, 170, 140), 2,
    )

    # стены
    for row_idx, line in enumerate(CASTLE_MAP):
        for col_idx, ch in enumerate(line):
            if ch == "#":
                cx = ox + (col_idx + 0.5) * cell
                cy = oy + (MAP_HEIGHT - 1 - row_idx + 0.5) * cell
                arcade.draw_rect_filled(
                    arcade.XYWH(cx, cy, cell - 1, cell - 1),
                    (90, 80, 70),
                )

    # враги
    for e in enemies:
        ex = ox + (e.center_x / TILE_SIZE) * cell
        ey = oy + (e.center_y / TILE_SIZE) * cell
        arcade.draw_rect_filled(arcade.XYWH(ex, ey, cell, cell), arcade.color.RED)

    # игрок
    px = ox + (player.center_x / TILE_SIZE) * cell
    py = oy + (player.center_y / TILE_SIZE) * cell
    arcade.draw_rect_filled(
        arcade.XYWH(px, py, cell + 2, cell + 2),
        arcade.color.CYAN,
    )


def draw_overlay(title: str, subtitle: str, color):
    arcade.draw_rect_filled(
        arcade.XYWH(SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2, SCREEN_WIDTH, SCREEN_HEIGHT),
        (0, 0, 0, 180),
    )
    arcade.draw_text(
        title, SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2 + 40,
        color, 48, anchor_x="center", bold=True,
    )
    arcade.draw_text(
        subtitle, SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2 - 20,
        arcade.color.WHITE, 20, anchor_x="center",
    )