import math

import arcade

from .config import *
from .textures import TEX, build_textures, draw_tex
from .view import DungeonView


class ContractMenuView(arcade.View):
    """Меню выбора контракта: бесплатный или платный, но с большей наградой."""

    CARD_W, CARD_H, GAP = 340, 400, 36

    def __init__(self, tier=0, wallet=25, won=False):
        super().__init__()
        build_textures()
        self.tier = tier
        self.wallet = wallet
        self.won = won
        self.selected = 0
        self.time = 0.0

    def next_tier(self, c):
        return self.tier + (c["add"] if self.won else max(0, c["add"] - 1))

    def card_rect(self, i):
        total = 3 * self.CARD_W + 2 * self.GAP
        left = (SCREEN_WIDTH - total) / 2 + i * (self.CARD_W + self.GAP)
        bottom = (SCREEN_HEIGHT - self.CARD_H) / 2 - 20
        return left, left + self.CARD_W, bottom, bottom + self.CARD_H

    def on_update(self, dt):
        self.time += dt

    def on_draw(self):
        self.clear()
        arcade.draw_lrbt_rectangle_filled(0, SCREEN_WIDTH, 0, SCREEN_HEIGHT, (14, 15, 24))
        title = "Контракт выполнен!" if self.won else "Выбор контракта"
        arcade.draw_text(title, SCREEN_WIDTH / 2, SCREEN_HEIGHT - 80, TEXT, 38,
                         anchor_x="center", anchor_y="center", bold=True)
        draw_tex("coin", SCREEN_WIDTH / 2 - 40, SCREEN_HEIGHT - 128, 28, 28)
        arcade.draw_text(str(self.wallet), SCREEN_WIDTH / 2 - 20, SCREEN_HEIGHT - 138, COIN_COLOR, 22)

        for i, c in enumerate(CONTRACTS):
            l, r, b, t = self.card_rect(i)
            afford = self.wallet >= c["cost"]
            sel = i == self.selected
            lift = 8 if sel else 0
            b += lift
            t += lift
            col = c["color"] if afford else (90, 90, 100)
            arcade.draw_lrbt_rectangle_filled(l, r, b, t, (30, 32, 50) if afford else (24, 25, 34))
            arcade.draw_lrbt_rectangle_filled(l, r, t - 70, t, (*col, 255 if afford else 140))
            arcade.draw_lrbt_rectangle_outline(l, r, b, t, (255, 255, 255) if sel else col, 4 if sel else 2)
            cx = (l + r) / 2
            arcade.draw_text(c["name"], cx, t - 35, (15, 15, 25), 28,
                             anchor_x="center", anchor_y="center", bold=True)
            arcade.draw_text(f"Уровень {self.next_tier(c) + 1}", cx, t - 105, TEXT, 20,
                             anchor_x="center", anchor_y="center")
            arcade.draw_text(c["desc"], cx, t - 160, (190, 190, 205), 15, width=self.CARD_W - 50,
                             multiline=True, anchor_x="center", anchor_y="top", align="center")
            guards = min(6, 2 + self.next_tier(c) // 2)
            arcade.draw_text(f"Охранников в комнате: ~{guards}", cx, b + 130, (220, 150, 150), 15,
                             anchor_x="center", anchor_y="center")
            arcade.draw_text(f"Награда: x{c['mult']}", cx, b + 100, (150, 220, 160), 15,
                             anchor_x="center", anchor_y="center")
            if c["cost"] == 0:
                label, lc = "БЕСПЛАТНО", (150, 220, 160)
            else:
                label, lc = str(c["cost"]), COIN_COLOR if afford else (200, 90, 90)
                draw_tex("coin", cx - 34, b + 50, 26, 26)
            arcade.draw_text(label, cx - (12 if c["cost"] else 0) + (0 if c["cost"] == 0 else 0),
                             b + 40, lc, 22, anchor_x="center" if c["cost"] == 0 else "left", bold=True)
            if not afford:
                arcade.draw_text(f"Не хватает {c['cost'] - self.wallet}", cx, b + 14, (200, 90, 90), 13,
                                 anchor_x="center")
            arcade.draw_text(f"[{i + 1}]", l + 12, t - 28, (15, 15, 25), 14)
        arcade.draw_text("← → / мышь — выбор   |   ENTER / клик / 1-3 — взять контракт",
                         SCREEN_WIDTH / 2, 36, (150, 150, 170), 14, anchor_x="center")

    def start(self, i):
        c = CONTRACTS[i]
        if self.wallet < c["cost"]:
            return
        self.window.show_view(DungeonView(self.next_tier(c), self.wallet - c["cost"], c))

    def on_key_press(self, key, modifiers):
        if key in (arcade.key.LEFT, arcade.key.A):
            self.selected = (self.selected - 1) % 3
        elif key in (arcade.key.RIGHT, arcade.key.D):
            self.selected = (self.selected + 1) % 3
        elif key in (arcade.key.ENTER, arcade.key.SPACE):
            self.start(self.selected)
        elif key == arcade.key.KEY_1:
            self.start(0)
        elif key == arcade.key.KEY_2:
            self.start(1)
        elif key == arcade.key.KEY_3:
            self.start(2)

    def hit(self, x, y):
        for i in range(3):
            l, r, b, t = self.card_rect(i)
            if l <= x <= r and b <= y <= t + 8:
                return i
        return None

    def on_mouse_motion(self, x, y, dx, dy):
        i = self.hit(x, y)
        if i is not None:
            self.selected = i

    def on_mouse_press(self, x, y, button, modifiers):
        i = self.hit(x, y)
        if i is not None:
            self.selected = i
            self.start(i)
