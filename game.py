"""Окно игры и основной игровой цикл."""

import math
import arcade
from arcade.experimental import Shadertoy  # ⬅ для шейдерного режима
from pathlib import Path
from shadows import draw_shadows

from settings import (
    SCREEN_WIDTH, SCREEN_HEIGHT, SCREEN_TITLE, BACKGROUND_COLOR,
    TILE_SIZE,
    PLAYER_SPEED, ENEMY_SPEED,
    PLAYER_TURN_SPEED, TURN_ANGLE_SIGN, ENEMIES_ENABLED,
    PLAYER_SCALE, ENEMY_SCALE,
    PLAYER_ATTACK_DAMAGE, PLAYER_ATTACK_RANGE,
    PLAYER_ATTACK_COOLDOWN, PLAYER_KNOCKBACK,
    ENEMY_CONTACT_DAMAGE, ENEMY_DAMAGE_COOLDOWN,
    SLASH_LIFETIME,
    CAMERA_ZOOM, VISIBILITY_RADIUS,
    CONTROL_MODE, MOUSE_DEADZONE, MOUSE_SLOW_RADIUS,
    FOG_MODE, SHADER_RAY_SAMPLES,  # ⬅ новое
)
from maps import CASTLE_MAP, MAP_HEIGHT, MAP_WIDTH
from textures import (
    FLOOR_TEX, WALL_TEX, KNIGHT_FRAMES, ENEMY_TEX, SLASH_TEX,
)
from entities import Player, Enemy
from ui import (
    draw_hp_bar, draw_enemies_left, draw_hints,
    draw_minimap, draw_overlay,
)

HINT_TEXT = {
    "wasd": "WASD/стрелки — движение   |   SPACE или ЛКМ — удар",
    "mouse": "Мышь — движение и прицел   |   ЛКМ или SPACE — удар",
    "hybrid": "WASD — движение   |   Мышь — прицел   |   ЛКМ или SPACE — удар",
}


class GameView(arcade.View):
    def on_draw(self):
        self.clear()
        with self.camera.activate():
            self.floor_list.draw()  # 1. пол
            draw_shadows(  # 2. тени — ДО стен
                player_pos=(self.player.center_x, self.player.center_y),
                rect_walls=self.wall_list,  # ← ваше имя SpriteList стен
                color=(0, 0, 0, 200),
            )
            self.wall_list.draw()  # 3. стены (перекроют свою тень)
            self.player_list.draw()
            self.enemy_list.draw()
        # 4. UI рисуется без камеры, тени его не затронут


class Game(arcade.Window):
    def __init__(self):
        super().__init__(SCREEN_WIDTH, SCREEN_HEIGHT, SCREEN_TITLE)
        arcade.set_background_color(BACKGROUND_COLOR)
        self.camera = arcade.Camera2D()
        self.gui_camera = arcade.Camera2D()
        self.gui_camera.position = (SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2)
        self.keys_pressed = set()
        self.mouse_screen_x = SCREEN_WIDTH / 2
        self.mouse_screen_y = SCREEN_HEIGHT / 2

        # --- Шейдерный туман ---
        self.shadertoy = None
        self.channel_walls = None
        self.channel_scene = None
        if FOG_MODE == "shader":
            self.load_shader()

        self.setup()

    def load_shader(self):
        shader_path = Path("shaders/fog.glsl")
        window_size = self.get_size()
        self.shadertoy = Shadertoy.create_from_file(window_size, shader_path)

        self.channel_walls = self.shadertoy.ctx.framebuffer(
            color_attachments=[self.shadertoy.ctx.texture(window_size, components=4)]
        )
        self.channel_scene = self.shadertoy.ctx.framebuffer(
            color_attachments=[self.shadertoy.ctx.texture(window_size, components=4)]
        )
        self.shadertoy.channel_0 = self.channel_walls.color_attachments[0]
        self.shadertoy.channel_1 = self.channel_scene.color_attachments[0]

    # ---------- Инициализация ----------
    def setup(self):
        self.scene = arcade.Scene()
        self.scene.add_sprite_list("Floor")
        self.scene.add_sprite_list("Walls", use_spatial_hash=True)
        self.scene.add_sprite_list("Enemies")
        self.scene.add_sprite_list("Player")
        self.scene.add_sprite_list("Effects")

        self.player_start = (1, 1)
        self.build_map()

        col, row = self.player_start
        self.player = Player(KNIGHT_FRAMES, scale=PLAYER_SCALE)
        self.player.center_x = col * TILE_SIZE + TILE_SIZE / 2
        self.player.center_y = (MAP_HEIGHT - 1 - row) * TILE_SIZE + TILE_SIZE / 2
        self.player.angle = 0
        self.scene.add_sprite("Player", self.player)

        self.physics_engine = arcade.PhysicsEngineSimple(
            self.player, self.scene["Walls"]
        )

        self.game_over = False
        self.victory = False
        self.keys_pressed.clear()
        self.camera.position = self.player.position
        self.camera.zoom = CAMERA_ZOOM

    def build_map(self):
        for row_idx, line in enumerate(CASTLE_MAP):
            for col_idx, ch in enumerate(line):
                wx = col_idx * TILE_SIZE + TILE_SIZE / 2
                wy = (MAP_HEIGHT - 1 - row_idx) * TILE_SIZE + TILE_SIZE / 2

                floor = arcade.Sprite(FLOOR_TEX)
                floor.center_x = wx
                floor.center_y = wy
                self.scene.add_sprite("Floor", floor)

                if ch == "#":
                    w = arcade.Sprite(WALL_TEX)
                    w.center_x = wx
                    w.center_y = wy
                    self.scene.add_sprite("Walls", w)
                elif ch == "E" and ENEMIES_ENABLED:
                    e = Enemy(ENEMY_TEX, scale=ENEMY_SCALE)
                    e.center_x = wx
                    e.center_y = wy
                    self.scene.add_sprite("Enemies", e)
                elif ch == "P":
                    self.player_start = (col_idx, row_idx)

    # ---------- Ввод ----------
    def on_key_press(self, key, modifiers):
        if self.game_over or self.victory:
            if key == arcade.key.R:
                self.setup()
            return
        self.keys_pressed.add(key)
        if key == arcade.key.SPACE:
            self.attack()

    def on_key_release(self, key, modifiers):
        self.keys_pressed.discard(key)

    def on_mouse_motion(self, x, y, dx, dy):
        self.mouse_screen_x = x
        self.mouse_screen_y = y

    def on_mouse_drag(self, x, y, dx, dy, buttons, modifiers):
        self.mouse_screen_x = x
        self.mouse_screen_y = y

    def on_mouse_press(self, x, y, button, modifiers):
        self.mouse_screen_x = x
        self.mouse_screen_y = y
        if self.game_over or self.victory:
            return
        if button == arcade.MOUSE_BUTTON_LEFT:
            self.attack()

    # ---------- Атака ----------
    def attack(self):
        if not self.player.can_attack():
            return
        self.player.attack_cooldown = PLAYER_ATTACK_COOLDOWN

        rad = math.radians(TURN_ANGLE_SIGN * self.player.angle)
        offset = 42
        sx = self.player.center_x + math.cos(rad) * offset
        sy = self.player.center_y + math.sin(rad) * offset

        slash = arcade.Sprite(SLASH_TEX)
        slash.center_x = sx
        slash.center_y = sy
        slash.angle = self.player.angle
        slash.lifetime = SLASH_LIFETIME
        self.scene.add_sprite("Effects", slash)

        walls = self.scene["Walls"]
        to_remove = []
        for enemy in self.scene["Enemies"]:
            dx = enemy.center_x - self.player.center_x
            dy = enemy.center_y - self.player.center_y
            dist = math.hypot(dx, dy)
            if dist < PLAYER_ATTACK_RANGE and dist > 0:
                dot = dx * math.cos(rad) + dy * math.sin(rad)
                if dot > 0:
                    enemy.take_damage(PLAYER_ATTACK_DAMAGE)
                    kx = dx / dist * PLAYER_KNOCKBACK
                    ky = dy / dist * PLAYER_KNOCKBACK
                    old = (enemy.center_x, enemy.center_y)
                    enemy.center_x += kx
                    enemy.center_y += ky
                    if arcade.check_for_collision_with_list(enemy, walls):
                        enemy.center_x, enemy.center_y = old
                    if enemy.is_dead:
                        to_remove.append(enemy)
        for e in to_remove:
            e.remove_from_sprite_lists()

    # ---------- Мышь -> мир ----------
    def _mouse_world_pos(self):
        cam = self.camera.position
        wx = cam.x + (self.mouse_screen_x - SCREEN_WIDTH / 2) / self.camera.zoom
        wy = cam.y + (self.mouse_screen_y - SCREEN_HEIGHT / 2) / self.camera.zoom
        return wx, wy

    # ---------- Логика ----------
    def on_update(self, delta_time):
        if self.game_over or self.victory:
            return

        vx = vy = 0.0
        moving = False
        rotation_target = None

        if CONTROL_MODE == "mouse":
            mx, my = self._mouse_world_pos()
            dx = mx - self.player.center_x
            dy = my - self.player.center_y
            dist = math.hypot(dx, dy)
            if dist > 3:
                rotation_target = TURN_ANGLE_SIGN * math.degrees(math.atan2(dy, dx))
            if dist > MOUSE_DEADZONE:
                speed_factor = min(1.0, dist / MOUSE_SLOW_RADIUS)
                vx = dx / dist * speed_factor
                vy = dy / dist * speed_factor
                moving = True

        elif CONTROL_MODE == "hybrid":
            if arcade.key.A in self.keys_pressed or arcade.key.LEFT in self.keys_pressed:
                vx -= 1.0
            if arcade.key.D in self.keys_pressed or arcade.key.RIGHT in self.keys_pressed:
                vx += 1.0
            if arcade.key.W in self.keys_pressed or arcade.key.UP in self.keys_pressed:
                vy += 1.0
            if arcade.key.S in self.keys_pressed or arcade.key.DOWN in self.keys_pressed:
                vy -= 1.0
            if vx or vy:
                norm = math.hypot(vx, vy)
                vx /= norm
                vy /= norm
                moving = True

            mx, my = self._mouse_world_pos()
            ddx = mx - self.player.center_x
            ddy = my - self.player.center_y
            if abs(ddx) > 0.1 or abs(ddy) > 0.1:
                rotation_target = TURN_ANGLE_SIGN * math.degrees(math.atan2(ddy, ddx))

        else:  # "wasd"
            if arcade.key.A in self.keys_pressed or arcade.key.LEFT in self.keys_pressed:
                vx -= 1.0
            if arcade.key.D in self.keys_pressed or arcade.key.RIGHT in self.keys_pressed:
                vx += 1.0
            if arcade.key.W in self.keys_pressed or arcade.key.UP in self.keys_pressed:
                vy += 1.0
            if arcade.key.S in self.keys_pressed or arcade.key.DOWN in self.keys_pressed:
                vy -= 1.0
            if vx or vy:
                norm = math.hypot(vx, vy)
                vx /= norm
                vy /= norm
                moving = True
                rotation_target = TURN_ANGLE_SIGN * math.degrees(math.atan2(vy, vx))

        if rotation_target is not None:
            self.player.rotate_towards(rotation_target, delta_time, PLAYER_TURN_SPEED)

        self.player.change_x = vx * PLAYER_SPEED * delta_time
        self.player.change_y = vy * PLAYER_SPEED * delta_time
        self.physics_engine.update()

        self.player.update_cooldowns(delta_time)
        self.player.update_animation(delta_time, moving)
        self.player.update_shoulders(delta_time)

        for fx in list(self.scene["Effects"]):
            fx.lifetime -= delta_time
            if fx.lifetime <= 0:
                fx.remove_from_sprite_lists()

        if ENEMIES_ENABLED:
            walls = self.scene["Walls"]
            for enemy in self.scene["Enemies"]:
                enemy.update_cooldowns(delta_time)
                enemy.update_ai(self.player, walls, delta_time, ENEMY_SPEED)
                if arcade.check_for_collision(self.player, enemy) and enemy.can_damage_player():
                    self.player.take_damage(ENEMY_CONTACT_DAMAGE)
                    enemy.damage_timer = ENEMY_DAMAGE_COOLDOWN
                    if self.player.is_dead:
                        self.game_over = True
            if len(self.scene["Enemies"]) == 0:
                self.victory = True

        self.camera.position = self.player.position

    # ---------- Tile-туман (для слабых ПК) ----------
    def _has_los(self, x0, y0, x1, y1):
        dx = abs(x1 - x0)
        dy = abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy
        x, y = x0, y0
        while (x, y) != (x1, y1):
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x += sx
            if e2 < dx:
                err += dx
                y += sy
            if (x, y) != (x1, y1):
                if not (0 <= x < MAP_WIDTH and 0 <= y < MAP_HEIGHT):
                    return False
                if CASTLE_MAP[MAP_HEIGHT - 1 - y][x] == "#":
                    return False
        return True

    def compute_visible_tiles(self):
        px = int(self.player.center_x // TILE_SIZE)
        py = int(self.player.center_y // TILE_SIZE)
        R = VISIBILITY_RADIUS
        visible = set()
        for dy in range(-R, R + 1):
            for dx in range(-R, R + 1):
                if dx * dx + dy * dy > R * R:
                    continue
                tx, ty = px + dx, py + dy
                if not (0 <= tx < MAP_WIDTH and 0 <= ty < MAP_HEIGHT):
                    continue
                if self._has_los(px, py, tx, ty):
                    visible.add((tx, ty))
        return visible

    def draw_fog_tile(self):
        cam_x = self.camera.position.x
        cam_y = self.camera.position.y
        zoom = self.camera.zoom
        half_w = (SCREEN_WIDTH / 2) / zoom + TILE_SIZE
        half_h = (SCREEN_HEIGHT / 2) / zoom + TILE_SIZE

        min_tx = max(0, int((cam_x - half_w) // TILE_SIZE))
        max_tx = min(MAP_WIDTH - 1, int((cam_x + half_w) // TILE_SIZE))
        min_ty = max(0, int((cam_y - half_h) // TILE_SIZE))
        max_ty = min(MAP_HEIGHT - 1, int((cam_y + half_h) // TILE_SIZE))

        px_tile = int(self.player.center_x // TILE_SIZE)
        py_tile = int(self.player.center_y // TILE_SIZE)
        R = VISIBILITY_RADIUS
        visible = self.compute_visible_tiles()

        for ty in range(min_ty, max_ty + 1):
            for tx in range(min_tx, max_tx + 1):
                ddx = tx - px_tile
                ddy = ty - py_tile
                dist_t = math.hypot(ddx, ddy)

                if (tx, ty) in visible:
                    if dist_t < R * 0.55:
                        continue
                    alpha = int(180 * (dist_t - R * 0.55) / (R * 0.45))
                else:
                    alpha = 220

                if alpha <= 0:
                    continue

                wx = tx * TILE_SIZE + TILE_SIZE / 2
                wy = ty * TILE_SIZE + TILE_SIZE / 2
                arcade.draw_rect_filled(
                    arcade.XYWH(wx, wy, TILE_SIZE, TILE_SIZE),
                    (0, 0, 0, alpha),
                )

    # ---------- Отрисовка ----------
    def on_draw(self):
        self.clear()

        if FOG_MODE == "shader" and self.shadertoy is not None:
            # 1. Стены в channel 0 (для окклюзии)
            self.channel_walls.use()
            self.channel_walls.clear(color=(0, 0, 0, 0))
            self.camera.use()
            self.scene["Walls"].draw()

            # 2. Вся сцена в channel 1
            self.channel_scene.use()
            self.channel_scene.clear(color=(0, 0, 0, 0))
            self.camera.use()
            self.scene.draw()
            self.player.draw_shoulders()

            # 3. Шейдер на экран
            self.use()
            self.clear()

            cam = self.camera.position
            zoom = self.camera.zoom
            screen_x = (self.player.center_x - cam.x) * zoom + SCREEN_WIDTH / 2
            screen_y = (self.player.center_y - cam.y) * zoom + SCREEN_HEIGHT / 2

            self.shadertoy.program['lightPosition'] = (screen_x, screen_y)
            self.shadertoy.program['lightSize'] = VISIBILITY_RADIUS * TILE_SIZE * zoom
            self.shadertoy.render()

        else:  # tile-режим
            self.camera.use()
            self.scene.draw()
            self.draw_fog_tile()
            self.player.draw_shoulders()

        # UI
        self.gui_camera.use()
        draw_hp_bar(self.player)
        if ENEMIES_ENABLED:
            draw_enemies_left(len(self.scene["Enemies"]))
        draw_hints(HINT_TEXT.get(CONTROL_MODE, HINT_TEXT["wasd"]))
        draw_minimap(self.player, self.scene["Enemies"])

        if self.game_over:
            draw_overlay("ВЫ ПАЛИ", "Нажмите R для перезапуска", arcade.color.RED)
        if self.victory:
            draw_overlay("ЗАМОК ОЧИЩЕН!", "Нажмите R для перезапуска", arcade.color.GOLD)
