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

        # статичные тексты, создаются один раз
        self.title_text = arcade.Text(
            "",
            SCREEN_WIDTH / 2,
            SCREEN_HEIGHT - 80,
            TEXT,
            38,
            anchor_x="center",
            anchor_y="center",
            bold=True,
        )
        self.wallet_text = arcade.Text(
            "",
            SCREEN_WIDTH / 2 - 20,
            SCREEN_HEIGHT - 138,
            COIN_COLOR,
            22,
        )
        self.hint_text = arcade.Text(
            "← → / мышь — выбор | ENTER / клик / 1-3 — взять контракт",
            SCREEN_WIDTH / 2,
            36,
            (150, 150, 170),
            14,
            anchor_x="center",
        )

        # тексты для карточек: по одному набору на контракт
        # Индексы: 0 — имя, 1 — уровень, 2 — описание,
        # 3 — охранники, 4 — награда, 5 — цена, 6 — «не хватает», 7 — номер
        self.card_texts = [self._make_card_texts(i) for i in range(3)]
        self._update_texts()

    def _make_card_texts(self, i):
        """Создаёт текстовые объекты для карточки контракта i."""
        return {
            "name": arcade.Text(
                "", 0, 0, (15, 15, 25), 28,
                anchor_x="center", anchor_y="center", bold=True,
            ),
            "level": arcade.Text(
                "", 0, 0, TEXT, 20,
                anchor_x="center", anchor_y="center",
            ),
            "desc": arcade.Text(
                "", 0, 0, (190, 190, 205), 15,
                width=self.CARD_W - 50,
                multiline=True,
                anchor_x="center",
                anchor_y="top",
                align="center",
            ),
            "guards": arcade.Text(
                "", 0, 0, (220, 150, 150), 15,
                anchor_x="center", anchor_y="center",
            ),
            "reward": arcade.Text(
                "", 0, 0, (150, 220, 160), 15,
                anchor_x="center", anchor_y="center",
            ),
            "cost": arcade.Text(
                "", 0, 0, COIN_COLOR, 22,
                anchor_x="center", bold=True,
            ),
            "short": arcade.Text(
                "", 0, 0, (200, 90, 90), 13,
                anchor_x="center",
            ),
            "number": arcade.Text(
                "", 0, 0, (15, 15, 25), 14,
            ),
        }

    def next_tier(self, c):
        return self.tier + (c["add"] if self.won else max(0, c["add"] - 1))

    def card_rect(self, i):
        total = 3 * self.CARD_W + 2 * self.GAP
        left = (SCREEN_WIDTH - total) / 2 + i * (self.CARD_W + self.GAP)
        bottom = (SCREEN_HEIGHT - self.CARD_H) / 2 - 20
        return left, left + self.CARD_W, bottom, bottom + self.CARD_H

    def on_update(self, dt):
        self.time += dt

    def _update_texts(self):
        """Обновляет все динамические тексты перед отрисовкой."""
        self.title_text.text = (
            "Контракт выполнен!" if self.won else "Выбор контракта"
        )
        self.wallet_text.text = str(self.wallet)

        for i, c in enumerate(CONTRACTS):
            t = self.card_texts[i]
            l, r, b, top = self.card_rect(i)
            lift = 8 if i == self.selected else 0
            b += lift
            top += lift
            cx = (l + r) / 2

            t["name"].text = c["name"]
            t["name"].position = (cx, top - 35)

            t["level"].text = f"Уровень {self.next_tier(c) + 1}"
            t["level"].position = (cx, top - 105)

            t["desc"].text = c["desc"]
            t["desc"].position = (cx, top - 160)

            guards = min(6, 2 + self.next_tier(c) // 2)
            t["guards"].text = f"Охранников в комнате: ~{guards}"
            t["guards"].position = (cx, b + 130)

            t["reward"].text = f"Награда: x{c['mult']}"
            t["reward"].position = (cx, b + 100)

            afford = self.wallet >= c["cost"]
            if c["cost"] == 0:
                label = "БЕСПЛАТНО"
                lc = (150, 220, 160)
                anchor_x = "center"
                cost_x = cx
            else:
                label = str(c["cost"])
                lc = COIN_COLOR if afford else (200, 90, 90)
                anchor_x = "left"
                cost_x = cx - 12  # coin уже нарисован левее

            t["cost"].text = label
            t["cost"].color = lc
            t["cost"].anchor_x = anchor_x
            t["cost"].position = (cost_x, b + 40)

            if not afford:
                t["short"].text = f"Не хватает {c['cost'] - self.wallet}"
                t["short"].position = (cx, b + 14)

            t["number"].text = f"[{i + 1}]"
            t["number"].position = (l + 12, top - 28)

    def on_draw(self):
        self.clear()
        arcade.draw_lrbt_rectangle_filled(
            0, SCREEN_WIDTH, 0, SCREEN_HEIGHT, (14, 15, 24)
        )

        self._update_texts()

        # верхняя часть
        self.title_text.draw()
        draw_tex("coin", SCREEN_WIDTH / 2 - 40, SCREEN_HEIGHT - 128, 28, 28)
        self.wallet_text.draw()

        # карточки
        for i, c in enumerate(CONTRACTS):
            l, r, b, top = self.card_rect(i)
            afford = self.wallet >= c["cost"]
            sel = i == self.selected
            lift = 8 if sel else 0
            b += lift
            top += lift
            col = c["color"] if afford else (90, 90, 100)

            arcade.draw_lrbt_rectangle_filled(
                l, r, b, top,
                (30, 32, 50) if afford else (24, 25, 34),
            )
            arcade.draw_lrbt_rectangle_filled(
                l, r, top - 70, top,
                (*col, 255 if afford else 140),
            )
            arcade.draw_lrbt_rectangle_outline(
                l, r, b, top,
                (255, 255, 255) if sel else col,
                4 if sel else 2,
            )

            t = self.card_texts[i]
            for key in ("name", "level", "desc", "guards", "reward"):
                t[key].draw()

            # цена: монета только у платных контрактов
            cx = (l + r) / 2
            if c["cost"] != 0:
                draw_tex("coin", cx - 34, b + 50, 26, 26)
            t["cost"].draw()

            if not afford:
                t["short"].draw()

        # нижняя подсказка
        self.hint_text.draw()

    def start(self, i):
        c = CONTRACTS[i]
        if self.wallet < c["cost"]:
            return
        self.window.show_view(
            DungeonView(self.next_tier(c), self.wallet - c["cost"], c)
        )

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
