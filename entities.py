"""Игровые сущности — Player и Enemy. Наследуются от arcade.Sprite."""

import math
import arcade
from arcade.hitbox import HitBox
from settings import (
    PLAYER_MAX_HEALTH,
    ENEMY_MAX_HEALTH,
    PLAYER_ANIM_FRAME_TIME,
    TURN_ANGLE_SIGN,
    TILE_SIZE,
    SHOULDER_RADIUS,
    SHOULDER_DRAW_RADIUS,
    SHOULDER_HIT_RADIUS,
    SHOULDER_FLEX_MAX,
    SHOULDER_FLEX_SPEED,
    SHOULDER_FLEX_STEP,
)
from maps import CASTLE_MAP, MAP_WIDTH, MAP_HEIGHT


class Player(arcade.Sprite):
    def __init__(self, frames, scale=1.0):
        super().__init__(frames[0], scale=scale)
        self.frames = frames
        self._walk_frame = 0
        self._anim_timer = 0.0
        self.max_health = PLAYER_MAX_HEALTH
        self.health = PLAYER_MAX_HEALTH
        self.attack_cooldown = 0.0
        # Текущее отклонение плеч (0 = норма, SHOULDER_FLEX_MAX = прижато к спине)
        self.left_flex = 0.0
        self.right_flex = 0.0
        self._set_circular_hitbox()

    # ---------- Хитбокс тела (единственное, что сталкивается) ----------
    def _set_circular_hitbox(self):
        """
        Круглый хитбокс из 16 точек.
        Точки — ОТНОСИТЕЛЬНО ЦЕНТРА спрайта (0, 0).
        Радиус 16 × scale 0.75 = 12 px в мире → диаметр 24 px.
        """
        r = 15
        n = 16
        points = []
        for i in range(n):
            a = 2 * math.pi * i / n
            points.append((math.cos(a) * r, math.sin(a) * r))
        self.hit_box = HitBox(points)

    # ---------- Анимация ----------
    def update_animation(self, delta_time: float, moving: bool):
        if not moving:
            if self.texture is not self.frames[0]:
                self.texture = self.frames[0]
                self._set_circular_hitbox()
            self._anim_timer = 0.0
            self._walk_frame = 0
            return

        self._anim_timer += delta_time
        if self._anim_timer >= PLAYER_ANIM_FRAME_TIME:
            self._anim_timer -= PLAYER_ANIM_FRAME_TIME
            self._walk_frame = (self._walk_frame + 1) % 4
            self.texture = self.frames[1 + self._walk_frame]
            self._set_circular_hitbox()

    # ---------- Плечи: визуальная логика (без физики) ----------
    def update_shoulders(self, delta_time: float):
        """
        Для каждого плеча ищем минимальный flex (0..SHOULDER_FLEX_MAX),
        при котором плечо не пересекает стену. Это ЧИСТО ВИЗУАЛЬНО —
        на physics_engine и на коллизии тела это не влияет.
        """
        look_rad = math.radians(TURN_ANGLE_SIGN * self.angle)

        for side, name in ((-1, "left"), (1, "right")):
            current = getattr(self, f"{name}_flex")
            target = self._find_target_flex(look_rad, side)

            diff = target - current
            max_step = SHOULDER_FLEX_SPEED * delta_time
            if abs(diff) <= max_step:
                new_flex = target
            else:
                new_flex = current + math.copysign(max_step, diff)
            setattr(self, f"{name}_flex", new_flex)

    def _find_target_flex(self, look_rad, side):
        for deg in range(0, SHOULDER_FLEX_MAX + 1, SHOULDER_FLEX_STEP):
            if self._flex_is_free(look_rad, side, deg):
                return deg
        return SHOULDER_FLEX_MAX

    def _flex_is_free(self, look_rad, side, flex_deg):
        sx, sy = self._shoulder_pos_raw(look_rad, side, flex_deg)
        return not self._circle_hits_wall(sx, sy, SHOULDER_HIT_RADIUS)

    def _shoulder_pos_raw(self, look_rad, side, flex_deg):
        flex_rad = math.radians(flex_deg) * side
        angle = look_rad + side * math.pi / 2 + flex_rad
        sx = self.center_x + math.cos(angle) * SHOULDER_RADIUS
        sy = self.center_y + math.sin(angle) * SHOULDER_RADIUS
        return sx, sy

    # ---------- Проверка «точка в стене» (только для визуала плеч) ----------
    def _circle_hits_wall(self, x, y, r):
        for deg in (0, 45, 90, 135, 180, 225, 270, 315):
            rad = math.radians(deg)
            if self._point_is_wall(x + math.cos(rad) * r, y + math.sin(rad) * r):
                return True
        return self._point_is_wall(x, y)

    def _point_is_wall(self, wx, wy):
        tx = int(wx // TILE_SIZE)
        ty = int(wy // TILE_SIZE)
        if not (0 <= tx < MAP_WIDTH and 0 <= ty < MAP_HEIGHT):
            return True
        return CASTLE_MAP[MAP_HEIGHT - 1 - ty][tx] == "#"

    # ---------- Отрисовка плеч ----------
    def get_shoulder_pos(self, side):
        name = "left" if side == -1 else "right"
        flex = getattr(self, f"{name}_flex")
        look_rad = math.radians(TURN_ANGLE_SIGN * self.angle)
        return self._shoulder_pos_raw(look_rad, side, flex)

    def draw_shoulders(self):
        for side in (-1, 1):
            sx, sy = self.get_shoulder_pos(side)
            arcade.draw_circle_filled(sx, sy, SHOULDER_DRAW_RADIUS, (120, 130, 145, 255))
            arcade.draw_circle_outline(sx, sy, SHOULDER_DRAW_RADIUS, (60, 70, 85, 255), 2)

    # ---------- Бой / здоровье ----------
    def can_attack(self) -> bool:
        return self.attack_cooldown <= 0

    def update_cooldowns(self, delta_time: float):
        if self.attack_cooldown > 0:
            self.attack_cooldown -= delta_time

    def take_damage(self, amount: int):
        self.health = max(0, self.health - amount)

    @property
    def is_dead(self) -> bool:
        return self.health <= 0

    # ---------- Поворот ----------
    def rotate_towards(self, target_angle: float, delta_time: float, turn_speed: float):
        diff = (target_angle - self.angle + 180) % 360 - 180
        max_step = turn_speed * delta_time
        if abs(diff) <= max_step:
            self.angle = target_angle
        else:
            self.angle += math.copysign(max_step, diff)
        self.angle %= 360


class Enemy(arcade.Sprite):
    def __init__(self, texture, scale=1.0):
        super().__init__(texture, scale=scale)
        self.health = ENEMY_MAX_HEALTH
        self.damage_timer = 0.0

    def update_cooldowns(self, delta_time: float):
        if self.damage_timer > 0:
            self.damage_timer -= delta_time

    def can_damage_player(self) -> bool:
        return self.damage_timer <= 0

    def take_damage(self, amount: int):
        self.health -= amount

    @property
    def is_dead(self) -> bool:
        return self.health <= 0

    def update_ai(self, player, walls, delta_time: float, speed: float):
        dx = player.center_x - self.center_x
        dy = player.center_y - self.center_y
        dist = math.hypot(dx, dy)
        if dist < 5 or dist > 600:
            return

        ex = dx / dist * speed * delta_time
        ey = dy / dist * speed * delta_time
        self.angle = math.degrees(math.atan2(dy, dx))

        self.center_x += ex
        if arcade.check_for_collision_with_list(self, walls):
            self.center_x -= ex

        self.center_y += ey
        if arcade.check_for_collision_with_list(self, walls):
            self.center_y -= ey