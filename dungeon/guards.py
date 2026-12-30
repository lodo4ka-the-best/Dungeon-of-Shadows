"""Guard behavior, movement, combat, and room-boundary enforcement."""

import math
import random
from typing import Any

from .config import *


class GuardMixin:
    """Mixin that implements guard perception and state transitions."""

    def can_guard_see(self, g: dict[str, Any]) -> bool:
        """Return whether a guard can currently see the player."""
        dx, dy = self.player_x - g["x"], self.player_y - g["y"]
        dist = math.hypot(dx, dy)
        if dist > g["view_dist"] or g["stun"] > 0:
            return False
        if abs(angle_diff(math.atan2(dy, dx), g["angle"])) > g["fov"] / 2:
            return False
        for s in self.smokes:
            if math.hypot(self.player_x - s["x"], self.player_y - s["y"]) < s["radius"]:
                return False
        return self.has_los(g["x"], g["y"], self.player_x, self.player_y)

    def move_guard(self, g: dict[str, Any], vx: float, vy: float,
                   dt: float, speed: float) -> None:
        """Move a guard while preserving the guard's assigned-room boundary."""
        nx = g["x"] + vx * speed * dt
        ny = g["y"] + vy * speed * dt
        radius = GUARD_RADIUS * g.get("scale", 1.0)

        if self.guard_in_room(g, nx, g["y"]) and not self.collides(nx, g["y"], radius):
            g["x"] = nx
        if self.guard_in_room(g, g["x"], ny) and not self.collides(g["x"], ny, radius):
            g["y"] = ny

    def guard_in_room(self, g: dict[str, Any], x: float, y: float) -> bool:
        """Return whether a guard and its radius remain in its assigned room."""
        room = g.get("room")
        if room is None:
            return True

        # центр и четыре точки по радиусу, иначе при открытой двери
        # за границу вылезает половина спрайта
        radius = GUARD_RADIUS * g.get("scale", 1.0)
        for px, py in ((x, y),
                       (x - radius, y), (x + radius, y),
                       (x, y - radius), (x, y + radius),
                       (x - radius * 0.707, y - radius * 0.707),
                       (x - radius * 0.707, y + radius * 0.707),
                       (x + radius * 0.707, y - radius * 0.707),
                       (x + radius * 0.707, y + radius * 0.707)):
            tx, ty = int(px // TILE), int(py // TILE)
            if not room.inside(tx, ty):
                return False
            if self.grid[ty][tx] == DOOR:
                return False
        return True


    def update_guards(self, dt: float) -> None:
        """Update all guard states and actions for one frame."""
        for g in self.guards:
            if not g["alive"]:
                continue
            g["shoot_cd"] = max(0.0, g["shoot_cd"] - dt)
            g["stun"] = max(0.0, g["stun"] - dt)
            g["flash"] = max(0.0, g["flash"] - dt)
            g["sees"] = self.can_guard_see(g)
            g["seen"] = self.has_los(self.player_x, self.player_y, g["x"], g["y"])
            dx, dy = self.player_x - g["x"], self.player_y - g["y"]
            dist = math.hypot(dx, dy)

            if g["sees"]:
                g["state"] = "alert"
                g["target"] = (self.player_x, self.player_y)
                g["search_timer"] = 4.0
            elif g["state"] == "alert":
                g["state"] = "search"
                g["search_timer"] = 3.0

            if g["stun"] > 0:
                if dist < PLAYER_RADIUS + GUARD_RADIUS * g.get("scale", 1.0) + 2:
                    self.hurt_player(1)
                continue

            if g["state"] == "alert":
                g["angle"] += angle_diff(math.atan2(dy, dx), g["angle"]) * min(1, dt * 8)
                if dist > 150:
                    self.move_guard(g, dx / dist, dy / dist, dt, g["speed"])
                if dist < 540 and g["shoot_cd"] <= 0:
                    self.guard_shoot(g)

            elif g["state"] == "search":
                g["search_timer"] -= dt
                if g["target"] and g["search_timer"] > 0:
                    tdx, tdy = g["target"][0] - g["x"], g["target"][1] - g["y"]
                    td = math.hypot(tdx, tdy)
                    if td > 12:
                        g["angle"] += angle_diff(math.atan2(tdy, tdx), g["angle"]) * min(1, dt * 5)
                        self.move_guard(g, tdx / td, tdy / td, dt, g["speed"] * 0.85)
                    else:
                        # на месте последнего контакта: осматривается
                        g["angle"] += dt * 2.2
                else:
                    g["state"] = "return"

            else:
                # Чёткий маршрут: патрульный обходит заданные точки комнаты.
                if g["state"] == "return":
                    target = g["patrol"][g["patrol_i"]]
                    rdx = target[0] - g["x"]
                    rdy = target[1] - g["y"]
                    rd = math.hypot(rdx, rdy)
                    if rd < 10:
                        g["state"] = "patrol"
                    elif rd > 0:
                        g["angle"] += angle_diff(math.atan2(rdy, rdx), g["angle"]) * min(1, dt * 4)
                        self.move_guard(g, rdx / rd, rdy / rd, dt, g["speed"] * 0.6)
                else:
                    if g["patrol_pause"] > 0:
                        g["patrol_pause"] -= dt
                    else:
                        target = g["patrol"][g["patrol_i"]]
                        tdx, tdy = target[0] - g["x"], target[1] - g["y"]
                        td = math.hypot(tdx, tdy)
                        if td < 10:
                            g["patrol_i"] = (g["patrol_i"] + 1) % len(g["patrol"])
                            g["patrol_pause"] = random.uniform(0.25, 0.8)
                        else:
                            g["angle"] += angle_diff(math.atan2(tdy, tdx), g["angle"]) * min(1, dt * 4)
                            self.move_guard(g, tdx / td, tdy / td, dt, g["speed"] * 0.6)

            if dist < PLAYER_RADIUS + GUARD_RADIUS * g.get("scale", 1.0) + 2:
                self.hurt_player(1)

    def guard_shoot(self, g: dict[str, Any]) -> None:
        """Create the guard's projectiles using its class-specific pattern."""
        g["shoot_cd"] = g["shoot_cd"] if g["shoot_cd"] > 0 else 0
        shots = 1
        spread = 0.06
        if g["cls"] == "machinegunner":
            shots, spread = 3, 0.18
        elif g["cls"] == "sniper":
            spread = 0.012
        elif g["cls"] in ("boss1", "boss2"):
            shots, spread = 5, 0.24
        base = math.atan2(self.player_y - g["y"], self.player_x - g["x"])
        for i in range(shots):
            a = base + random.uniform(-spread, spread)
            self.guard_bullets.append({
                "x": g["x"], "y": g["y"], "life": 1.7,
                "vx": math.cos(a) * g["bullet_speed"],
                "vy": math.sin(a) * g["bullet_speed"],
                "damage": g["damage"], "color": g["color"],
            })

    def kill_guard(self, g: dict[str, Any]) -> None:
        """Remove a guard and spawn its loot or particles."""
        if not g["alive"]:
            return
        g["alive"] = False
        for _ in range(10):
            self.particles.append({"x": g["x"], "y": g["y"], "vx": random.uniform(-80, 80),
                                   "vy": random.uniform(-80, 80), "life": random.uniform(0.2, 0.5),
                                   "color": GUARD_COLOR})
        if g["key"]:
            self.pickups.append({"x": g["x"], "y": g["y"], "kind": "key", "grenade": None, "taken": False})
        else:
            kind = "cash" if random.random() < 0.2 else "coin"
            self.pickups.append({"x": g["x"], "y": g["y"], "kind": kind, "grenade": None, "taken": False})
