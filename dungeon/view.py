"""Main dungeon gameplay view and game-state update/rendering logic."""

import math
import random
from typing import Any

import arcade
from arcade.shape_list import ShapeElementList, create_polygon

from .config import *
from .levelgen import generate_level, reachable
from .textures import TEX, build_textures, draw_tex
from .visibility import VisibilityMixin
from .guards import GuardMixin


class DungeonView(VisibilityMixin, GuardMixin, arcade.View):
    """Arcade view containing the active dungeon run."""

    def __init__(self, tier: int = 0, wallet: int = 0,
                 contract: dict[str, Any] | None = None) -> None:
        """Implement __init__ behavior."""
        super().__init__()
        build_textures()
        self.contract = contract or CONTRACTS[0]
        self.tier = tier
        self.wallet = wallet
        self.move_stack = []
        self.mouse_x = SCREEN_WIDTH / 2
        self.mouse_y = SCREEN_HEIGHT / 2
        self.aim = 0.0
        self.messages = []
        self.world_cam = arcade.Camera2D()
        self.gui_cam = arcade.Camera2D()
        self._overlay_title = None
        self._overlay_subtitle = None
        self.setup_level()

    def _contract_menu(self, *args: Any, **kwargs: Any) -> Any:
        """Return a contract menu view without a circular import at module load."""
        from .menu import ContractMenuView
        return ContractMenuView(*args, **kwargs)

    # Создание уровня
    def setup_level(self) -> None:
        """Generate the level and initialize all per-run game state."""
        rng = random
        for _ in range(30):
            data = generate_level(self.tier, rng)
            rooms = data["rooms"]
            start_room = next(r for r in rooms.values() if r.kind == "start")
            exit_room = next(r for r in rooms.values() if r.kind == "exit")
            if reachable(data["grid"], (start_room.cx, start_room.cy),
                         (exit_room.cx, exit_room.cy)):
                break
        self.grid = data["grid"]
        self.rooms = list(rooms.values())
        self.corridors = data["corridors"]
        self.room_by_cell = rooms
        self.path = data["path"]
        self.start_room = start_room
        self.exit_room = exit_room

        # Двери на входах в комнаты. Они автоматически открываются рядом с игроком.
        self.room_doors = set()
        self.locked_doors = set()
        for r in self.rooms:
            for x, y in r.doors:
                if 0 <= x < MAP_W and 0 <= y < MAP_H and self.grid[y][x] == FLOOR:
                    self.grid[y][x] = DOOR
                    self.room_doors.add((x, y))

        self.guards = []
        self.pickups = []
        self.chests = []
        self.player_bullets = []
        self.guard_bullets = []
        self.grenades = []
        self.smokes = []
        self.particles = []
        self.messages.clear()

        self.player_x = (start_room.cx + 0.5) * TILE
        self.player_y = (start_room.cy + 0.5) * TILE
        self.cam_x, self.cam_y = self.player_x, self.player_y
        self.player_hp = PLAYER_MAX_HP
        self.invuln = 0.0
        self.attack_cd = 0.0
        self.throw_cd = 0.0
        self.key_owned = False
        self.level_done = False
        self.game_over = False
        self.show_help = True
        self.shift_held = False
        self.weapon = "knife"
        self.ammo = 12
        self.ammo_max = 12
        self.ammo_reserve = 36
        self.grenade_type = "frag"
        self.grenade_inv = {"frag": 2, "smoke": 2, "flash": 1}
        self.time = 0.0
        self.falling = {}
        self.hazards = {}
        self.move_stack.clear()
        self.portal = ((exit_room.cx + 0.5) * TILE, (exit_room.cy + 0.5) * TILE)

        for y in range(MAP_H):
            row = self.grid[y]
            for x in range(MAP_W):
                t = row[x]
                if t in (LAVA, SPIKE, FALLING):
                    self.hazards[(x, y)] = t
                    if t == FALLING:
                        self.falling[(x, y)] = None

        def make_guard(x: int, y: int, room: Any, cls_name: str,
                       boss: bool = False) -> dict[str, Any]:
            """Implement make_guard behavior."""
            c = GUARD_CLASSES[cls_name]
            patrol_tiles = [
                (room.x0 + 2, room.y0 + 2),
                (room.x0 + room.w - 3, room.y0 + 2),
                (room.x0 + room.w - 3, room.y0 + room.h - 3),
                (room.x0 + 2, room.y0 + room.h - 3),
                (room.cx, room.cy),
            ]
            patrol = []
            for px, py in patrol_tiles:
                if 0 <= px < MAP_W and 0 <= py < MAP_H and self.grid[py][px] == FLOOR:
                    patrol.append(((px + 0.5) * TILE, (py + 0.5) * TILE))
            if len(patrol) < 2:
                patrol = [((room.cx + 0.5) * TILE, (room.cy + 0.5) * TILE)]
            return {
                "x": (x + 0.5) * TILE, "y": (y + 0.5) * TILE, "room": room,
                "cls": cls_name, "boss": boss, "hp": c["hp"], "max_hp": c["hp"],
                "speed": c["speed"], "view_dist": c["view"], "fov": math.radians(c["fov"]),
                "shoot_cd": c["cd"], "damage": c["dmg"], "bullet_speed": c["bspeed"],
                "color": c["color"], "scale": c["scale"], "name": c["name"],
                "angle": random.uniform(-math.pi, math.pi),
                "state": "patrol", "target": None, "sees": False, "seen": False,
                "stun": 0.0, "flash": 0.0, "key": False, "alive": True,
                "patrol": patrol, "patrol_i": random.randrange(len(patrol)),
                "patrol_pause": 0.0, "search_timer": 0.0,
                "name_text": arcade.Text(c["name"], 0, 0, c["color"], 12,
                                         anchor_x="center", bold=True),
                "stun_text": arcade.Text("!", 0, 0, (255, 245, 150), 16,
                                         anchor_x="center"),
            }

        enemy_rooms = [r for r in self.rooms if r.kind == "enemy"]
        for r in enemy_rooms:
            count = min(6, 2 + self.tier // 2 + random.randint(0, 1))
            spots = [(x, y) for y in range(r.y0 + 1, r.y0 + r.h - 1)
                     for x in range(r.x0 + 1, r.x0 + r.w - 1)
                     if self.grid[y][x] == FLOOR and
                     all(abs(x - dx) + abs(y - dy) > 4 for dx, dy in r.doors)]
            random.shuffle(spots)
            pool = ["grunt"]
            if self.tier >= 1:
                pool += ["machinegunner", "sniper"]
            if self.tier >= 2:
                pool += ["juggernaut"]
            for x, y in spots[:count]:
                self.guards.append(make_guard(x, y, r, random.choice(pool)))

        # Боссы: один в дальней боевой комнате, второй — на сложных контрактах.
        boss_rooms = enemy_rooms[-2:] if len(enemy_rooms) > 1 else enemy_rooms
        if boss_rooms:
            r = boss_rooms[0]
            self.guards.append(make_guard(r.cx, r.cy, r, "boss1", boss=True))
        if self.tier >= 2 and len(boss_rooms) > 1:
            r = boss_rooms[1]
            self.guards.append(make_guard(r.cx, r.cy, r, "boss2", boss=True))

        if self.guards:
            last = None
            for cell in reversed(self.path):
                rr = self.room_by_cell[cell]
                if rr.kind == "enemy":
                    last = rr
                    break
            holders = [g for g in self.guards if g["room"] is last]
            carrier = random.choice(holders or self.guards)
            carrier["key"] = True
            carrier["hp"] = GUARD_HP + 1

        self.place_pickups()
        self.place_chests()
        self.build_static_batch()
        self.vis_cache = None
        self.build_segments()
        self.update_visit()
        self._setup_text()

    def _setup_text(self) -> None:
        """Create HUD/static Text objects once per level."""
        self._wallet_text = arcade.Text(
            str(self.wallet), 68, SCREEN_HEIGHT - 80, COIN_COLOR, 18)
        self._level_text = arcade.Text(
            f"Уровень {self.tier + 1} — {self.contract['name']}",
            36, SCREEN_HEIGHT - 108, TEXT, 16)
        self._key_text = arcade.Text(
            "Ключ: " + ("есть" if self.key_owned else "нет"),
            36, SCREEN_HEIGHT - 134,
            KEY_COLOR if self.key_owned else (150, 142, 142), 15)
        self._weapon_text = arcade.Text(
            "Оружие: " + ("нож" if self.weapon == "knife" else "пистолет"),
            36, SCREEN_HEIGHT - 160, TEXT, 15)
        self._grenade_text = arcade.Text(
            f"Граната: {self.grenade_type} x{self.grenade_inv[self.grenade_type]}",
            36, SCREEN_HEIGHT - 186, GRENADE_COLOR, 15)
        self._ammo_text = arcade.Text(
            f"Патроны: {self.ammo} / {self.ammo_reserve}",
            36, SCREEN_HEIGHT - 212, (225, 205, 130), 15)
        self._boss_hud_text = arcade.Text(
            "", SCREEN_WIDTH / 2, SCREEN_HEIGHT - 26,
            (255, 255, 255), 14, anchor_x="center", bold=True)
        self._help_text = arcade.Text(
            "WASD — движение | Мышь — прицел | ЛКМ — атака | ПКМ — граната | "
            "Колесо — оружие | Shift+колесо — тип гранаты | E — перезарядка",
            SCREEN_WIDTH / 2, 20, (160, 156, 175), 12, anchor_x="center")
        self._restart_label = arcade.Text(
            "Перезапуск", SCREEN_WIDTH - 184, 23, (210, 210, 225), 12,
            anchor_x="center", anchor_y="center")
        self._help_label = arcade.Text(
            "Подсказки", SCREEN_WIDTH - 60, 23, (210, 210, 225), 12,
            anchor_x="center", anchor_y="center")

    def free_floor_tiles(self, room: Any, margin: int = 1) -> list[tuple[int, int]]:
        """Implement free_floor_tiles behavior."""
        return [(x, y) for y in range(room.y0 + margin, room.y0 + room.h - margin)
                for x in range(room.x0 + margin, room.x0 + room.w - margin)
                if self.grid[y][x] == FLOOR]

    def add_pickup(self, tile: tuple[int, int], kind: str,
                   grenade: str | None = None) -> None:
        """Implement add_pickup behavior."""
        self.pickups.append({"x": (tile[0] + 0.5) * TILE, "y": (tile[1] + 0.5) * TILE,
                             "kind": kind, "grenade": grenade, "taken": False})

    def place_pickups(self) -> None:
        """Implement place_pickups behavior."""
        s = self.start_room
        for ox, oy, kind, g in ((2, 0, "coin", None), (3, 0, "coin", None),
                                (0, 2, "medkit", None), (-2, 0, "grenade", "smoke")):
            self.add_pickup((s.cx + ox, s.cy + oy), kind, g)
        for r in self.rooms:
            tiles = self.free_floor_tiles(r)
            random.shuffle(tiles)
            if r.kind == "treasure":
                for t in tiles[:5]:
                    self.add_pickup(t, "coin")
                self.add_pickup(tiles[5], "medkit")
                self.add_pickup(tiles[-1], "cash")
                self.add_pickup(tiles[6], "grenade", random.choice(["frag", "smoke", "flash"]))
                self.add_pickup(tiles[-2], "ammo")
                if self.tier >= 2:
                    self.add_pickup(tiles[7], "grenade", random.choice(["frag", "flash"]))
            elif r.kind == "enemy":
                for t in tiles[:random.randint(1, 3)]:
                    self.add_pickup(t, "coin")

    def place_chests(self) -> None:
        """Implement place_chests behavior."""
        candidates = []
        for r in self.rooms:
            if r.kind in ("start", "exit"):
                continue
            tiles = [t for t in self.free_floor_tiles(r, 2) if t not in self.hazards]
            if tiles:
                candidates.append((r, random.choice(tiles)))
        random.shuffle(candidates)
        count = min(len(candidates), 2 + max(0, self.tier // 2))
        for r, (x, y) in candidates[:count]:
            self.chests.append({"x": (x + 0.5) * TILE, "y": (y + 0.5) * TILE,
                                "opened": False, "room": r})

    def open_chest(self, chest: dict[str, Any]) -> None:
        """Implement open_chest behavior."""
        chest["opened"] = True
        tile = (int(chest["x"] // TILE), int(chest["y"] // TILE))
        loot = ["cash", "ammo"]
        loot.append(random.choice(["medkit", "frag", "smoke", "flash"]))
        if random.random() < 0.35:
            loot.append("cash")
        offsets = [(1, 0), (-1, 0), (0, 1), (0, -1)]
        for kind, (dx, dy) in zip(loot, offsets):
            tx, ty = tile[0] + dx, tile[1] + dy
            if 0 <= tx < MAP_W and 0 <= ty < MAP_H and self.grid[ty][tx] == FLOOR:
                g = kind if kind in ("frag", "smoke", "flash") else None
                self.add_pickup((tx, ty), kind, g)
        self.toast("Сундук открыт: лут на полу")

    def update_chests(self) -> None:
        """Implement update_chests behavior."""
        for c in self.chests:
            if not c["opened"] and math.hypot(c["x"] - self.player_x, c["y"] - self.player_y) < 30:
                self.open_chest(c)

    def build_static_batch(self) -> None:
        """Cache the dungeon floor and wall rendering batch."""
        """Статический пол. Стены рисуются отдельно, только когда они видны."""
        batch = ShapeElementList()
        g = self.grid
        for y in range(MAP_H):
            for x in range(MAP_W):
                if g[y][x] == WALL:
                    continue
                x0, y0 = x * TILE, y * TILE
                quad = [(x0, y0), (x0 + TILE, y0), (x0 + TILE, y0 + TILE), (x0, y0 + TILE)]
                batch.append(create_polygon(quad, FLOOR_A if (x + y) % 2 == 0 else FLOOR_B))
        self.static_batch = batch
        self.tile_shapes = {}
        self.reveal_key = None
        self.reveal_list = None

    def wall_tile_shapes(self, x: int, y: int) -> list[Any]:
        """Implement wall_tile_shapes behavior."""
        key = (x, y, self.grid[y][x])
        shapes = self.tile_shapes.get(key)
        if shapes is not None:
            return shapes
        x0, y0 = x * TILE, y * TILE
        quad = [(x0, y0), (x0 + TILE, y0), (x0 + TILE, y0 + TILE), (x0, y0 + TILE)]
        if self.grid[y][x] == DOOR:
            inset = [(x0 + 5, y0 + 5), (x0 + TILE - 5, y0 + 5),
                     (x0 + TILE - 5, y0 + TILE - 5), (x0 + 5, y0 + TILE - 5)]
            shapes = [create_polygon(quad, GATE_COLOR), create_polygon(inset, (105, 45, 45))]
        else:
            shapes = [create_polygon(quad, WALL_BASE)]
            if y > 0 and self.grid[y - 1][x] not in (WALL, DOOR):
                fh = 16
                shapes.append(create_polygon(
                    [(x0, y0), (x0 + TILE, y0), (x0 + TILE, y0 + fh), (x0, y0 + fh)], WALL_FACE))
                shapes.append(create_polygon(
                    [(x0, y0 + fh), (x0 + TILE, y0 + fh), (x0 + TILE, y0 + fh + 3),
                     (x0, y0 + fh + 3)], WALL_EDGE))
            else:
                shapes.append(create_polygon(
                    [(x0 + 3, y0 + 3), (x0 + TILE - 3, y0 + 3),
                     (x0 + TILE - 3, y0 + TILE - 3), (x0 + 3, y0 + TILE - 3)], (38, 40, 60)))
        self.tile_shapes[key] = shapes
        return shapes

    # Геометрия
    def tile_at(self, wx: float, wy: float) -> tuple[int, int]:
        """Implement tile_at behavior."""
        return int(wx // TILE), int(wy // TILE)

    def door_open(self, tx: int, ty: int) -> bool:
        """Implement door_open behavior."""
        if (tx, ty) in self.locked_doors:
            return False
        cx, cy = (tx + 0.5) * TILE, (ty + 0.5) * TILE
        return math.hypot(self.player_x - cx, self.player_y - cy) < TILE * 2.3

    def blocked(self, tx: int, ty: int) -> bool:
        """Implement blocked behavior."""
        if tx < 0 or ty < 0 or tx >= MAP_W or ty >= MAP_H:
            return True
        t = self.grid[ty][tx]
        if t == DOOR:
            return not self.door_open(tx, ty)
        return t == WALL

    def collides(self, x: float, y: float, r: float) -> bool:
        """Implement collides behavior."""
        for ox, oy in ((-r, -r), (r, -r), (r, r), (-r, r), (0, -r), (0, r), (-r, 0), (r, 0)):
            tx, ty = self.tile_at(x + ox, y + oy)
            if self.blocked(tx, ty):
                return True
        return False

    def has_los(self, x0: float, y0: float, x1: float, y1: float) -> bool:
        """Implement has_los behavior."""
        dx, dy = x1 - x0, y1 - y0
        dist = math.hypot(dx, dy)
        if dist < 1:
            return True
        steps = max(2, int(dist / (TILE * 0.4)))
        for i in range(1, steps):
            t = i / steps
            if self.blocked(*self.tile_at(x0 + dx * t, y0 + dy * t)):
                return False
        return True

    def room_at(self, tx: int, ty: int, margin: int = 0) -> Any:
        """Implement room_at behavior."""
        for r in self.rooms:
            if r.inside(tx, ty, margin):
                return r
        return None

    def to_world(self, sx: float, sy: float) -> tuple[float, float]:
        """Implement to_world behavior."""
        return self.cam_x + sx - SCREEN_WIDTH / 2, self.cam_y + sy - SCREEN_HEIGHT / 2

    def toast(self, text: str) -> None:
        """Implement toast behavior."""
        self.messages.append([
            arcade.Text(text, SCREEN_WIDTH / 2, SCREEN_HEIGHT - 60,
                        TEXT, 18, anchor_x="center"),
            2.2,
        ])

    def on_update(self, dt: float) -> None:
        """Implement on_update behavior."""
        self.time += dt
        if self.game_over or self.level_done:
            return
        self.attack_cd = max(0.0, self.attack_cd - dt)
        self.invuln = max(0.0, self.invuln - dt)
        self.throw_cd = max(0.0, self.throw_cd - dt)

        mx, my = self.to_world(self.mouse_x, self.mouse_y)
        if abs(mx - self.player_x) > 1 or abs(my - self.player_y) > 1:
            self.aim = math.atan2(my - self.player_y, mx - self.player_x)

        self.update_player(dt)
        self.update_rooms()
        self.update_guards(dt)
        self.update_bullets(dt)
        self.update_grenades(dt)
        self.update_traps(dt)
        self.update_pickups()
        self.update_chests()
        self.update_visit()

        k = min(1.0, dt * 9.0)
        self.cam_x += (self.player_x - self.cam_x) * k
        self.cam_y += (self.player_y - self.cam_y) * k

        if self.player_hp <= 0:
            self.game_over = True
        if (self.key_owned and
                math.hypot(self.player_x - self.portal[0], self.player_y - self.portal[1]) < 30):
            self.level_done = True
            self.wallet += int((20 + self.tier * 10) * self.contract["mult"])

    def update_player(self, dt: float) -> None:
        """Implement update_player behavior."""
        if not self.move_stack:
            return
        dx, dy = self.move_stack[-1]
        nx = self.player_x + dx * PLAYER_SPEED * dt
        ny = self.player_y + dy * PLAYER_SPEED * dt
        if not self.collides(nx, self.player_y, PLAYER_RADIUS):
            self.player_x = nx
        if not self.collides(self.player_x, ny, PLAYER_RADIUS):
            self.player_y = ny

    def update_visit(self) -> None:
        """Implement update_visit behavior."""
        tx, ty = self.tile_at(self.player_x, self.player_y)
        r = self.room_at(tx, ty)
        if r:
            r.visited = True

    def set_doors(self, room: Any, closed: bool) -> None:
        """Implement set_doors behavior."""
        for x, y in room.doors:
            if 0 <= x < MAP_W and 0 <= y < MAP_H:
                self.grid[y][x] = DOOR
                self.room_doors.add((x, y))
                if closed:
                    self.locked_doors.add((x, y))
                else:
                    self.locked_doors.discard((x, y))
        room.locked = closed
        self.build_segments()

    def update_rooms(self) -> None:
        """Implement update_rooms behavior."""
        tx, ty = self.tile_at(self.player_x, self.player_y)
        for r in self.rooms:
            if r.kind != "enemy":
                continue
            alive = any(g["alive"] and g["room"] is r for g in self.guards)
            if not r.cleared and not r.locked and alive and r.inside(tx, ty, 2):
                self.set_doors(r, True)
                self.toast("Двери заперты!")
            elif r.locked and not alive:
                self.set_doors(r, False)
                r.cleared = True
                self.toast("Комната зачищена")
                self.add_pickup((r.cx, r.cy), "coin")
                if random.random() < 0.4:
                    self.add_pickup((r.cx + 1, r.cy), "medkit")

    def hurt_player(self, amount: int) -> None:
        """Implement hurt_player behavior."""
        if self.invuln > 0:
            return
        self.player_hp -= amount
        self.invuln = PLAYER_INVULN

    def update_bullets(self, dt: float) -> None:
        """Implement update_bullets behavior."""
        for b in self.player_bullets[:]:
            b["x"] += b["vx"] * dt
            b["y"] += b["vy"] * dt
            b["life"] -= dt
            if b["life"] <= 0 or self.blocked(*self.tile_at(b["x"], b["y"])):
                self.player_bullets.remove(b)
                continue
            for g in self.guards:
                if g["alive"] and math.hypot(b["x"] - g["x"], b["y"] - g["y"]) < GUARD_RADIUS + 5:
                    g["hp"] -= 1
                    g["flash"] = 0.12
                    g["state"], g["target"] = "search", (self.player_x, self.player_y)
                    if g["hp"] <= 0:
                        self.kill_guard(g)
                    self.player_bullets.remove(b)
                    break
        for b in self.guard_bullets[:]:
            b["x"] += b["vx"] * dt
            b["y"] += b["vy"] * dt
            b["life"] -= dt
            if b["life"] <= 0 or self.blocked(*self.tile_at(b["x"], b["y"])):
                self.guard_bullets.remove(b)
            elif math.hypot(b["x"] - self.player_x, b["y"] - self.player_y) < PLAYER_RADIUS + 5:
                self.hurt_player(b.get("damage", 1))
                self.guard_bullets.remove(b)

    def update_grenades(self, dt: float) -> None:
        """Implement update_grenades behavior."""
        for s in self.smokes[:]:
            s["life"] -= dt
            if s["life"] <= 0:
                self.smokes.remove(s)
        for gr in self.grenades[:]:
            gr["life"] -= dt
            if gr["life"] <= 0:
                self.detonate(gr)
                self.grenades.remove(gr)
        for p in self.particles[:]:
            p["life"] -= dt
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
            if p["life"] <= 0:
                self.particles.remove(p)

    def update_traps(self, dt: float) -> None:
        """Implement update_traps behavior."""
        t = self.tile_at(self.player_x, self.player_y)
        kind = self.hazards.get(t)
        if kind == LAVA:
            self.hurt_player(1)
        elif kind == SPIKE:
            if self.time % 2.2 < 1.0:
                self.hurt_player(1)
        elif kind == FALLING:
            timer = self.falling.get(t)
            if timer is None:
                self.falling[t] = 0.55
        for tile, timer in list(self.falling.items()):
            if timer is None:
                continue
            timer -= dt
            if timer <= 0:
                self.hazards[tile] = LAVA
                self.grid[tile[1]][tile[0]] = LAVA
                del self.falling[tile]
            else:
                self.falling[tile] = timer

    def update_pickups(self) -> None:
        """Implement update_pickups behavior."""
        for p in self.pickups:
            if p["taken"]:
                continue
            if math.hypot(p["x"] - self.player_x, p["y"] - self.player_y) > 24:
                continue
            if p["kind"] == "coin":
                self.wallet += 5
                p["taken"] = True
            elif p["kind"] == "cash":
                self.wallet += 25
                p["taken"] = True
                self.toast("+25 $")
            elif p["kind"] == "medkit":
                if self.player_hp < PLAYER_MAX_HP:
                    self.player_hp = min(PLAYER_MAX_HP, self.player_hp + 2)
                    p["taken"] = True
                    self.toast("Аптечка использована")
            elif p["kind"] == "grenade":
                self.grenade_inv[p["grenade"]] += 1
                p["taken"] = True
                self.toast("Граната: " + p["grenade"])
            elif p["kind"] == "key":
                self.key_owned = True
                p["taken"] = True
                self.toast("Ключ получен! Идите к порталу.")
            elif p["kind"] == "ammo":
                self.ammo_reserve += 12
                p["taken"] = True
                self.toast("+12 патронов")

    # Бой
    def player_attack(self) -> None:
        """Implement player_attack behavior."""
        if self.attack_cd > 0:
            return
        if self.weapon == "knife":
            self.attack_cd = KNIFE_CD
            self.particles.append({"x": self.player_x + math.cos(self.aim) * 30,
                                   "y": self.player_y + math.sin(self.aim) * 30,
                                   "vx": 0, "vy": 0, "life": 0.12, "color": (255, 245, 210)})
            for g in self.guards:
                if not g["alive"]:
                    continue
                dx, dy = g["x"] - self.player_x, g["y"] - self.player_y
                if math.hypot(dx, dy) > KNIFE_RANGE:
                    continue
                if abs(angle_diff(math.atan2(dy, dx), self.aim)) > KNIFE_ARC:
                    continue
                behind = abs(angle_diff(g["angle"], math.atan2(dy, dx))) < math.radians(80)
                if not g["sees"] and behind:
                    if g["cls"] in BACKSTAB_IMMUNE:
                        g["hp"] -= 2
                        g["flash"] = 0.2
                        g["state"], g["target"] = "alert", (self.player_x, self.player_y)
                        self.toast("Броня: со спины не убить одним ударом")
                        if g["hp"] <= 0:
                            self.kill_guard(g)
                    else:
                        self.kill_guard(g)
                        self.toast("Тихое убийство")
                else:
                    g["hp"] -= KNIFE_DAMAGE
                    g["flash"] = 0.15
                    g["state"], g["target"] = "alert", (self.player_x, self.player_y)
                    if g["hp"] <= 0:
                        self.kill_guard(g)
        else:
            if self.ammo <= 0:
                self.toast("Патроны кончились. E — перезарядка")
                return
            self.ammo -= 1
            self.attack_cd = PISTOL_CD
            self.player_bullets.append({
                "x": self.player_x + math.cos(self.aim) * 18,
                "y": self.player_y + math.sin(self.aim) * 18,
                "vx": math.cos(self.aim) * PISTOL_SPEED, "vy": math.sin(self.aim) * PISTOL_SPEED,
                "life": PISTOL_RANGE / PISTOL_SPEED})
            for g in self.guards:
                if g["alive"] and math.hypot(g["x"] - self.player_x, g["y"] - self.player_y) < 500:
                    g["state"], g["target"] = "search", (self.player_x, self.player_y)

    def throw_grenade(self) -> None:
        """Implement throw_grenade behavior."""
        if self.throw_cd > 0:
            return
        kind = self.grenade_type
        if self.grenade_inv[kind] <= 0:
            self.toast("Нет такой гранаты")
            return
        self.grenade_inv[kind] -= 1
        self.throw_cd = 0.7
        d = 200.0
        tx, ty = self.player_x, self.player_y
        for i in range(1, 11):
            nx = self.player_x + math.cos(self.aim) * d * i / 10
            ny = self.player_y + math.sin(self.aim) * d * i / 10
            if self.blocked(*self.tile_at(nx, ny)):
                break
            tx, ty = nx, ny
        self.grenades.append({"x": tx, "y": ty, "life": 0.55, "kind": kind})

    def detonate(self, gr: dict[str, Any]) -> None:
        """Implement detonate behavior."""
        if gr["kind"] == "smoke":
            self.smokes.append({"x": gr["x"], "y": gr["y"], "radius": 130, "life": 6.0})
        elif gr["kind"] == "flash":
            for g in self.guards:
                if g["alive"] and math.hypot(g["x"] - gr["x"], g["y"] - gr["y"]) < 260:
                    g["stun"], g["flash"] = 3.0, 0.5
            self.toast("Флешка")
        else:
            for g in self.guards:
                if g["alive"] and math.hypot(g["x"] - gr["x"], g["y"] - gr["y"]) < 120:
                    g["hp"] -= 3
                    if g["hp"] <= 0:
                        self.kill_guard(g)
            for _ in range(18):
                a = random.uniform(0, math.tau)
                s = random.uniform(40, 170)
                self.particles.append({"x": gr["x"], "y": gr["y"], "vx": math.cos(a) * s,
                                       "vy": math.sin(a) * s, "life": random.uniform(0.2, 0.55),
                                       "color": (255, 140, 50)})

    # Ввод
    DIRS = {arcade.key.W: (0, 1), arcade.key.UP: (0, 1),
            arcade.key.S: (0, -1), arcade.key.DOWN: (0, -1),
            arcade.key.A: (-1, 0), arcade.key.LEFT: (-1, 0),
            arcade.key.D: (1, 0), arcade.key.RIGHT: (1, 0)}

    def on_key_press(self, key: int, modifiers: int) -> None:
        """Implement on_key_press behavior."""
        if key in (arcade.key.LSHIFT, arcade.key.RSHIFT):
            self.shift_held = True
            return
        if self.game_over or self.level_done:
            if key in (arcade.key.ENTER, arcade.key.SPACE, arcade.key.KEY_1,
                       arcade.key.KEY_2, arcade.key.KEY_3):
                self.window.show_view(self._contract_menu(self.tier, self.wallet, won=self.level_done))
            return
        if key in self.DIRS:
            d = self.DIRS[key]
            if d in self.move_stack:
                self.move_stack.remove(d)
            self.move_stack.append(d)
        elif key == arcade.key.SPACE:
            self.player_attack()
        elif key == arcade.key.E:
            need = self.ammo_max - self.ammo
            take = min(need, self.ammo_reserve)
            if take > 0:
                self.ammo += take
                self.ammo_reserve -= take
                self.toast("Перезарядка")
            else:
                self.toast("Нет запаса патронов")

    def on_key_release(self, key: int, modifiers: int) -> None:
        """Implement on_key_release behavior."""
        if key in (arcade.key.LSHIFT, arcade.key.RSHIFT):
            self.shift_held = False
        if key in self.DIRS:
            d = self.DIRS[key]
            if d in self.move_stack:
                self.move_stack.remove(d)

    def on_mouse_scroll(self, x: float, y: float, scroll_x: float, scroll_y: float) -> None:
        """Switch weapons or grenade types with the mouse wheel."""
        if self.game_over or self.level_done or scroll_y == 0:
            return
        if self.shift_held:
            order = ["frag", "smoke", "flash"]
            direction = 1 if scroll_y > 0 else -1
            index = order.index(self.grenade_type)
            self.grenade_type = order[(index + direction) % len(order)]
        else:
            self.weapon = "pistol" if scroll_y > 0 else "knife"
            self.toast("Оружие: " + ("пистолет" if self.weapon == "pistol" else "нож"))

    def on_mouse_motion(self, x: float, y: float, dx: float, dy: float) -> None:
        """Implement on_mouse_motion behavior."""
        self.mouse_x, self.mouse_y = x, y

    def on_mouse_drag(self, x: float, y: float, dx: float, dy: float,
                      buttons: int, modifiers: int) -> None:
        """Implement on_mouse_drag behavior."""
        self.mouse_x, self.mouse_y = x, y

    def on_mouse_press(self, x: float, y: float, button: int, modifiers: int) -> None:
        """Implement on_mouse_press behavior."""
        self.mouse_x, self.mouse_y = x, y
        if button == arcade.MOUSE_BUTTON_LEFT and 8 <= y <= 38:
            if SCREEN_WIDTH - 120 <= x <= SCREEN_WIDTH:
                self.show_help = not self.show_help
                return
            if SCREEN_WIDTH - 244 <= x < SCREEN_WIDTH - 120:
                self.setup_level()
                return
        if self.game_over or self.level_done:
            return
        if button == arcade.MOUSE_BUTTON_LEFT:
            self.player_attack()
        elif button == arcade.MOUSE_BUTTON_RIGHT:
            self.throw_grenade()

    # Отрисовка
    def rect(self, cx: float, cy: float, w: float, h: float,
             color: tuple[int, ...]) -> None:
        """Implement rect behavior."""
        arcade.draw_lrbt_rectangle_filled(cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2, color)

    def on_draw(self) -> None:
        """Implement on_draw behavior."""
        self.clear()
        self.world_cam.position = (self.cam_x, self.cam_y)
        self.world_cam.use()
        self.static_batch.draw()
        self.draw_hazards()
        self.draw_portal()
        self.draw_patrol_routes()
        self.draw_darkness()
        self.draw_doors()
        self.draw_chests()
        self.draw_pickups()
        self.draw_guards()
        self.draw_projectiles()
        self.draw_player()

        self.gui_cam.use()
        self.draw_ui()
        self.draw_minimap()
        if self.level_done:
            self.overlay("УРОВЕНЬ ПРОЙДЕН", "ENTER — выбрать контракт", PORTAL_COLOR)
        elif self.game_over:
            self.overlay("ВЫ ПАЛИ", "Кнопка «Перезапуск» — заново   ENTER — выбрать контракт", (225, 70, 70))

    def on_screen(self, x: float, y: float, pad: float = TILE * 2) -> bool:
        """Implement on_screen behavior."""
        return (abs(x - self.cam_x) < SCREEN_WIDTH / 2 + pad and
                abs(y - self.cam_y) < SCREEN_HEIGHT / 2 + pad)

    def draw_hazards(self) -> None:
        """Implement draw_hazards behavior."""
        for (tx, ty), kind in self.hazards.items():
            cx, cy = (tx + 0.5) * TILE, (ty + 0.5) * TILE
            if not self.on_screen(cx, cy):
                continue
            if kind == LAVA:
                k = 0.8 + 0.2 * math.sin(self.time * 5 + tx + ty)
                self.rect(cx, cy, TILE, TILE, (int(LAVA_COLOR[0] * k), int(LAVA_COLOR[1] * k), int(LAVA_COLOR[2] * k)))
            elif kind == SPIKE:
                up = self.time % 2.2 < 1.0
                self.rect(cx, cy, TILE - 6, TILE - 6, (40, 42, 58))
                for i in (-1, 0, 1):
                    for j in (-1, 0, 1):
                        px, py = cx + i * 11, cy + j * 11
                        if up:
                            arcade.draw_triangle_filled(px - 4, py - 4, px + 4, py - 4, px, py + 6, SPIKE_COLOR)
                        else:
                            arcade.draw_circle_filled(px, py, 2, (90, 92, 110))
            elif kind == FALLING:
                warn = self.falling.get((tx, ty)) is not None
                self.rect(cx, cy, TILE - 2, TILE - 2, (150, 100, 70) if warn else (96, 82, 74))
                arcade.draw_lrbt_rectangle_outline(cx - TILE / 2 + 2, cx + TILE / 2 - 2,
                                                   cy - TILE / 2 + 2, cy + TILE / 2 - 2,
                                                   (255, 140, 70) if warn else (60, 50, 46), 2)

    def draw_chests(self) -> None:
        """Implement draw_chests behavior."""
        for c in self.chests:
            if not self.on_screen(c["x"], c["y"]) or not self.point_visible(c["x"], c["y"]):
                continue
            draw_tex("chest_open" if c["opened"] else "chest", c["x"], c["y"] + 2, 38, 38)
            if not c["opened"]:
                arcade.draw_circle_filled(c["x"], c["y"] - 16, 3, (255, 230, 120))

    def draw_doors(self) -> None:
        """Implement draw_doors behavior."""
        for x, y in self.room_doors:
            cx, cy = (x + 0.5) * TILE, (y + 0.5) * TILE
            if not self.on_screen(cx, cy) or not self.point_visible(cx, cy):
                continue
            opened = self.door_open(x, y)
            if opened:
                # открытая дверь: только боковые стойки
                self.rect(cx - TILE / 2 + 3, cy, 6, TILE - 4, (85, 62, 52))
                self.rect(cx + TILE / 2 - 3, cy, 6, TILE - 4, (85, 62, 52))
            else:
                self.rect(cx, cy, TILE - 4, TILE - 4, (105, 48, 48) if (x, y) in self.locked_doors else (80, 58, 50))
                arcade.draw_lrbt_rectangle_outline(cx - TILE / 2 + 2, cx + TILE / 2 - 2,
                                                   cy - TILE / 2 + 2, cy + TILE / 2 - 2,
                                                   (220, 130, 90), 2)
                self.rect(cx, cy, 5, TILE - 8, (50, 35, 30))

    def draw_portal(self) -> None:
        """Implement draw_portal behavior."""
        px, py = self.portal
        if not self.on_screen(px, py):
            return
        active = self.key_owned
        col = PORTAL_COLOR if active else (80, 70, 110)
        pulse = 1.0 + 0.1 * math.sin(self.time * 4)
        arcade.draw_circle_filled(px, py, 24 * pulse, (*col, 120))
        arcade.draw_circle_outline(px, py, 24 * pulse, col, 3)
        arcade.draw_circle_outline(px, py, 14 * pulse, col, 2)

    def draw_pickups(self) -> None:
        """Implement draw_pickups behavior."""
        for p in self.pickups:
            if p["taken"] or not self.on_screen(p["x"], p["y"]):
                continue
            if not self.point_visible(p["x"], p["y"]):
                continue
            x, y, k = p["x"], p["y"], p["kind"]
            bob = math.sin(self.time * 3 + x * 0.05) * 2
            arcade.draw_ellipse_filled(x, y - 9, 18, 7, (0, 0, 0, 80))
            if k == "coin":
                w = max(4.0, abs(math.cos(self.time * 4 + x * 0.02)) * 24)
                draw_tex("coin", x, y + bob, w, 24)
            elif k == "cash":
                draw_tex("cash", x, y + bob, 30, 30)
            elif k == "medkit":
                draw_tex("medkit", x, y + bob, 28, 28)
            elif k == "key":
                draw_tex("key", x, y + bob, 30, 30)
            elif k == "grenade":
                draw_tex(p["grenade"], x, y + bob, 26, 26)
            elif k == "ammo":
                for i in (-1, 0, 1):
                    self.rect(x + i * 7, y + bob, 5, 16, (210, 180, 90))
                    self.rect(x + i * 7, y + bob + 8, 5, 5, (150, 90, 50))

    # Слепая зона: прямые из игрока через углы стен

    def draw_guards(self) -> None:
        """Implement draw_guards behavior."""
        for g in self.guards:
            if not g["alive"] or not self.on_screen(g["x"], g["y"]):
                continue
            gx, gy = g["x"], g["y"]
            if not self.point_visible(gx, gy):
                continue
            near = math.hypot(gx - self.player_x, gy - self.player_y) < 80
            if not (g["seen"] or near or self.has_los(self.player_x, self.player_y, gx, gy)):
                continue
            x, y = g["x"], g["y"]
            if g["state"] == "alert" and g["stun"] <= 0:
                pts = [(x, y)]
                for i in range(13):
                    a = g["angle"] - GUARD_FOV / 2 + GUARD_FOV * i / 12
                    pts.append((x + math.cos(a) * GUARD_VIEW_DIST, y + math.sin(a) * GUARD_VIEW_DIST))
                arcade.draw_polygon_filled(pts, (255, 50, 50, 22))
            scale = g["scale"]
            # Фонарик охранника
            pts = [(x, y)]
            for i in range(17):
                a = g["angle"] - g["fov"] / 2 + g["fov"] * i / 16
                pts.append((x + math.cos(a) * g["view_dist"], y + math.sin(a) * g["view_dist"]))
            arcade.draw_polygon_filled(pts, (255, 238, 170, 18 if not g["boss"] else 28))
            arcade.draw_ellipse_filled(x, y - 14, 26 * scale, 10 * scale, (0, 0, 0, 100))
            arcade.draw_circle_outline(x, y, 18 * scale, g["color"], 2)
            name = "guard_r" if math.cos(g["angle"]) >= 0 else "guard_l"
            tint = (arcade.types.Color(255, 160, 160, 255) if g["flash"] > 0
                    else arcade.types.Color(255, 255, 255, 255))
            arcade.draw_texture_rect(TEX[name], arcade.XYWH(x, y + 2, 44 * scale, 44 * scale),
                                     color=tint, pixelated=True)
            if g["boss"]:
                g["name_text"].position = (x, y + 34 * scale)
                g["name_text"].draw()
            if g["key"]:
                draw_tex("key", x, y + 30, 20, 20)
            if g["stun"] > 0:
                g["stun_text"].position = (x, y + 20)
                g["stun_text"].draw()

    def draw_projectiles(self) -> None:
        """Implement draw_projectiles behavior."""
        for b in self.player_bullets:
            if self.point_visible(b["x"], b["y"]):
                arcade.draw_circle_filled(b["x"], b["y"], 4, (255, 240, 180))
        for b in self.guard_bullets:
            if self.point_visible(b["x"], b["y"]):
                arcade.draw_circle_filled(b["x"], b["y"], 4, (255, 110, 80))
        for gr in self.grenades:
            if self.point_visible(gr["x"], gr["y"]):
                arcade.draw_circle_filled(gr["x"], gr["y"], 7, GRENADE_COLOR)
        for s in self.smokes:
            if self.point_visible(s["x"], s["y"]):
                arcade.draw_circle_filled(s["x"], s["y"], s["radius"], (175, 175, 190, 90))
        for p in self.particles:
            if self.point_visible(p["x"], p["y"]):
                arcade.draw_circle_filled(p["x"], p["y"], 3, p["color"])

    def draw_player(self) -> None:
        """Implement draw_player behavior."""
        if self.invuln > 0 and int(self.time * 20) % 2 == 0:
            return
        x, y = self.player_x, self.player_y
        arcade.draw_ellipse_filled(x, y - 14, 26, 10, (0, 0, 0, 100))
        name = "player_r" if math.cos(self.aim) >= 0 else "player_l"
        draw_tex(name, x, y + 2, 44, 44)
        ex, ey = x + math.cos(self.aim) * 30, y + math.sin(self.aim) * 30
        arcade.draw_line(x + math.cos(self.aim) * 14, y + math.sin(self.aim) * 14, ex, ey,
                         (230, 235, 245) if self.weapon == "knife" else (70, 70, 85), 4)

    def draw_minimap(self) -> None:
        """Implement draw_minimap behavior."""
        s = 1.7
        ox, oy = SCREEN_WIDTH - 20 - MAP_W * s, SCREEN_HEIGHT - 20 - MAP_H * s
        arcade.draw_lrbt_rectangle_filled(ox - 4, ox + MAP_W * s + 4, oy - 4, oy + MAP_H * s + 4, (8, 8, 14, 190))
        for a, b, x0, y0, x1, y1 in self.corridors:
            if self.room_by_cell[a].visited or self.room_by_cell[b].visited:
                arcade.draw_lrbt_rectangle_filled(ox + x0 * s, ox + (x1 + 1) * s, oy + y0 * s, oy + (y1 + 1) * s,
                                                  (90, 96, 130))
        colors = {"start": (90, 170, 255), "enemy": (190, 80, 80), "treasure": (240, 200, 70), "exit": PORTAL_COLOR}
        for r in self.rooms:
            if r.visited:
                arcade.draw_lrbt_rectangle_filled(ox + r.x0 * s, ox + (r.x0 + r.w) * s,
                                                  oy + r.y0 * s, oy + (r.y0 + r.h) * s,
                                                  colors[r.kind] if r.cleared or r.kind != "enemy" else (150, 60, 60))
        for c in self.chests:
            if c["room"].visited:
                arcade.draw_circle_filled(ox + c["x"] / TILE * s, oy + c["y"] / TILE * s,
                                          2.5, (255, 225, 110) if not c["opened"] else (120, 105, 75))
        px, py = self.player_x / TILE, self.player_y / TILE
        arcade.draw_circle_filled(ox + px * s, oy + py * s, 3, (255, 255, 255))

    def draw_ui(self) -> None:
        """Implement draw_ui behavior."""
        for i in range(PLAYER_MAX_HP):
            c = (225, 60, 60) if i < self.player_hp else (62, 26, 26)
            x, y, r = 40 + i * 34, SCREEN_HEIGHT - 40, 11
            arcade.draw_circle_filled(x - r / 2.3, y + r / 4, r / 1.8, c)
            arcade.draw_circle_filled(x + r / 2.3, y + r / 4, r / 1.8, c)
            arcade.draw_triangle_filled(x - r, y + r / 6, x + r, y + r / 6, x, y - r, c)
        draw_tex("coin", 48, SCREEN_HEIGHT - 70, 24, 24)

        # Динамический текст HUD обновляется через .text / .color
        self._wallet_text.text = str(self.wallet)
        self._key_text.text = "Ключ: " + ("есть" if self.key_owned else "нет")
        self._key_text.color = KEY_COLOR if self.key_owned else (150, 142, 142)
        self._weapon_text.text = "Оружие: " + ("нож" if self.weapon == "knife" else "пистолет")
        self._grenade_text.text = f"Граната: {self.grenade_type} x{self.grenade_inv[self.grenade_type]}"
        self._ammo_text.text = f"Патроны: {self.ammo} / {self.ammo_reserve}"

        self._wallet_text.draw()
        self._level_text.draw()
        self._key_text.draw()
        self._weapon_text.draw()
        self._grenade_text.draw()
        self._ammo_text.draw()

        bosses = [g for g in self.guards if g["alive"] and g["boss"] and self.point_visible(g["x"], g["y"])]
        if bosses:
            b = bosses[0]
            w = 360
            x0 = SCREEN_WIDTH / 2 - w / 2
            y0 = SCREEN_HEIGHT - 52
            arcade.draw_lrbt_rectangle_filled(x0, x0 + w, y0, y0 + 18, (35, 20, 25))
            k = max(0.0, b["hp"] / b["max_hp"])
            arcade.draw_lrbt_rectangle_filled(x0 + 2, x0 + 2 + (w - 4) * k, y0 + 2, y0 + 16, b["color"])
            arcade.draw_lrbt_rectangle_outline(x0, x0 + w, y0, y0 + 18, (230, 160, 160), 2)
            self._boss_hud_text.text = b["name"]
            self._boss_hud_text.color = b["color"]
            self._boss_hud_text.draw()

        if self.show_help:
            self._help_text.draw()

        for center_x in (SCREEN_WIDTH - 184, SCREEN_WIDTH - 60):
            arcade.draw_lrbt_rectangle_filled(center_x - 60, center_x + 60, 8, 38, (30, 32, 50, 220))
            arcade.draw_lrbt_rectangle_outline(center_x - 60, center_x + 60, 8, 38, (120, 120, 145), 1)
        self._restart_label.draw()
        self._help_label.draw()

        for m in self.messages:
            m[1] -= 1 / 60
            m[0].draw()
        self.messages = [m for m in self.messages if m[1] > 0]

    def overlay(self, title: str, subtitle: str,
                color: tuple[int, ...]) -> None:
        """Implement overlay behavior."""
        arcade.draw_lrbt_rectangle_filled(0, SCREEN_WIDTH, 0, SCREEN_HEIGHT, (0, 0, 0, 185))
        if self._overlay_title is None:
            self._overlay_title = arcade.Text(
                title, SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2 + 30,
                color, 54, anchor_x="center", anchor_y="center", bold=True)
            self._overlay_subtitle = arcade.Text(
                subtitle, SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2 - 40,
                (225, 225, 225), 19, anchor_x="center", anchor_y="center")
        else:
            self._overlay_title.text = title
            self._overlay_title.color = color
            self._overlay_subtitle.text = subtitle
        self._overlay_title.draw()
        self._overlay_subtitle.draw()
