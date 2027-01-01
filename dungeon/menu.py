"""Contract-selection menu for starting and restarting dungeon runs."""

from typing import Any

import arcade

from .config import *
from .textures import build_textures, draw_tex
from .view import DungeonView


class ContractMenuView(arcade.View):
    """Меню выбора контракта: бесплатный или платный, но с большей наградой."""

    CARD_W, CARD_H, GAP = 340, 400, 36

    def __init__(self, tier: int = 0, wallet: int = 25, won: bool = False) -> None:
        """Implement __init__ behavior."""
        super().__init__()
        build_textures()
        self.tier = tier
        self.wallet = wallet
        self.won = won
        self.selected = 0
        self.time = 0.0

        title = "Контракт выполнен!" if self.won else "Выбор контракта"
        self.title_text = arcade.Text(
            title, SCREEN_WIDTH / 2, SCREEN_HEIGHT - 80,
            TEXT, 38, anchor_x="center", anchor_y="center", bold=True,
        )
        self.wallet_text = arcade.Text(
            str(self.wallet), SCREEN_WIDTH / 2 - 20, SCREEN_HEIGHT - 138,
            COIN_COLOR, 22,
        )
        self.hint_text = arcade.Text(
            "← → / мышь — выбор   |   ENTER / клик / 1-3 — взять контракт",
            SCREEN_WIDTH / 2, 36, (150, 150, 170), 14, anchor_x="center",
        )

        self.card_texts: list[dict[str, Any]] = []
        for i, c in enumerate(CONTRACTS):
            l, r, b, t = self.card_rect(i)
            cx = (l + r) / 2
            afford = self.wallet >= c["cost"]

            if c["cost"] == 0:
                label, lc = "БЕСПЛАТНО", (150, 220, 160)
                label_anchor, label_x_offset = "center", 0
            else:
                label, lc = str(c["cost"]), COIN_COLOR if afford else (200, 90, 90)
                label_anchor, label_x_offset = "left", -12

            guards = min(6, 2 + self.next_tier(c) // 2)

            self.card_texts.append({
                "name": arcade.Text(
                    c["name"], cx, t - 35, (15, 15, 25), 28,
                    anchor_x="center", anchor_y="center", bold=True,
                ),
                "level": arcade.Text(
                    f"Уровень {self.next_tier(c) + 1}", cx, t - 105, TEXT, 20,
                    anchor_x="center", anchor_y="center",
                ),
                "desc": arcade.Text(
                    c["desc"], cx, t - 160, (190, 190, 205), 15,
                    width=self.CARD_W - 50, multiline=True,
                    anchor_x="center", anchor_y="top", align="center",
                ),
                "guards": arcade.Text(
                    f"Охранников в комнате: ~{guards}", cx, b + 130,
                    (220, 150, 150), 15, anchor_x="center", anchor_y="center",
                ),
                "reward": arcade.Text(
                    f"Награда: x{c['mult']}", cx, b + 100,
                    (150, 220, 160), 15, anchor_x="center", anchor_y="center",
                ),
                "label": arcade.Text(
                    label, cx + label_x_offset, b + 40, lc, 22,
                    anchor_x=label_anchor, bold=True,
                ),
                "num": arcade.Text(
                    f"[{i + 1}]", l + 12, t - 28, (15, 15, 25), 14,
                ),
                "insufficient": (
                    arcade.Text(
                        f"Не хватает {c['cost'] - self.wallet}", cx, b + 14,
                        (200, 90, 90), 13, anchor_x="center",
                    )
                    if not afford else None
                ),
                "label_x_offset": label_x_offset,
                "has_coin": c["cost"] != 0,
                "coin_y": b + 50,
            })

        self._update_text_positions()

    def _update_text_positions(self) -> None:
        """Сдвинуть надписи карточек при смене выбранной карточки (lift)."""
        for i in range(len(CONTRACTS)):
            l, r, b, t = self.card_rect(i)
            lift = 8 if i == self.selected else 0
            b += lift
            t += lift
            cx = (l + r) / 2
            texts = self.card_texts[i]
            texts["name"].position = (cx, t - 35)
            texts["level"].position = (cx, t - 105)
            texts["desc"].position = (cx, t - 160)
            texts["guards"].position = (cx, b + 130)
            texts["reward"].position = (cx, b + 100)
            texts["label"].position = (cx + texts["label_x_offset"], b + 40)
            texts["num"].position = (l + 12, t - 28)
            texts["coin_y"] = b + 50
            if texts["insufficient"] is not None:
                texts["insufficient"].position = (cx, b + 14)

    def next_tier(self, c: dict[str, Any]) -> int:
        """Implement next_tier behavior."""
        return self.tier + (c["add"] if self.won else max(0, c["add"] - 1))

    def card_rect(self, i: int) -> tuple[float, float, float, float]:
        """Implement card_rect behavior."""
        total = 3 * self.CARD_W + 2 * self.GAP
        left = (SCREEN_WIDTH - total) / 2 + i * (self.CARD_W + self.GAP)
        bottom = (SCREEN_HEIGHT - self.CARD_H) / 2 - 20
        return left, left + self.CARD_W, bottom, bottom + self.CARD_H

    def on_update(self, dt: float) -> None:
        """Implement on_update behavior."""
        self.time += dt
        self._update_text_positions()

    def on_draw(self) -> None:
        """Implement on_draw behavior."""
        self.clear()
        arcade.draw_lrbt_rectangle_filled(0, SCREEN_WIDTH, 0, SCREEN_HEIGHT, (14, 15, 24))

        self.title_text.draw()
        draw_tex("coin", SCREEN_WIDTH / 2 - 40, SCREEN_HEIGHT - 128, 28, 28)
        self.wallet_text.draw()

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

            texts = self.card_texts[i]
            texts["name"].draw()
            texts["level"].draw()
            texts["desc"].draw()
            texts["guards"].draw()
            texts["reward"].draw()
            if texts["has_coin"]:
                draw_tex("coin", (l + r) / 2 - 34, texts["coin_y"], 26, 26)
            texts["label"].draw()
            if texts["insufficient"] is not None:
                texts["insufficient"].draw()
            texts["num"].draw()

        self.hint_text.draw()

    def start(self, i: int) -> None:
        """Implement start behavior."""
        c = CONTRACTS[i]
        if self.wallet < c["cost"]:
            return
        self.window.show_view(DungeonView(self.next_tier(c), self.wallet - c["cost"], c))

    def on_key_press(self, key: int, modifiers: int) -> None:
        """Implement on_key_press behavior."""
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

    def hit(self, x: float, y: float) -> int | None:
        """Implement hit behavior."""
        for i in range(3):
            l, r, b, t = self.card_rect(i)
            if l <= x <= r and b <= y <= t + 8:
                return i
        return None

    def on_mouse_motion(self, x: float, y: float, dx: float, dy: float) -> None:
        """Implement on_mouse_motion behavior."""
        i = self.hit(x, y)
        if i is not None:
            self.selected = i

    def on_mouse_press(self, x: float, y: float, button: int, modifiers: int) -> None:
        """Implement on_mouse_press behavior."""
        i = self.hit(x, y)
        if i is not None:
            self.selected = i
            self.start(i)
