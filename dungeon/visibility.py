"""Line-of-sight, darkness, and reveal rendering helpers."""

import math
from bisect import bisect_left
from typing import Any

import arcade
from arcade.shape_list import ShapeElementList, create_triangles_filled_with_colors

from .config import *


class VisibilityMixin:
    """Mixin that computes and draws player visibility."""

    def build_segments(self) -> None:
        """Отрезки границ стен ровно по краям клеток (прямые идут через настоящие углы)
        и список клеток стен, которые могут быть показаны."""
        g = self.grid

        def blk(x: int, y: int) -> bool:
            """Implement blk behavior."""
            return x < 0 or y < 0 or x >= MAP_W or y >= MAP_H or g[y][x] == WALL

        seg_h, seg_v = [], []
        for y in range(MAP_H):
            run_t = run_b = None
            for x in range(MAP_W + 1):
                inside = x < MAP_W and g[y][x] == WALL
                top = inside and y + 1 < MAP_H and not blk(x, y + 1)
                bot = inside and y > 0 and not blk(x, y - 1)
                if top and run_t is None:
                    run_t = x
                elif not top and run_t is not None:
                    seg_h.append(((y + 1) * TILE, run_t * TILE, x * TILE, 1))
                    run_t = None
                if bot and run_b is None:
                    run_b = x
                elif not bot and run_b is not None:
                    seg_h.append((y * TILE, run_b * TILE, x * TILE, -1))
                    run_b = None
        for x in range(MAP_W):
            run_r = run_l = None
            for y in range(MAP_H + 1):
                inside = y < MAP_H and g[y][x] == WALL
                right = inside and x + 1 < MAP_W and not blk(x + 1, y)
                left = inside and x > 0 and not blk(x - 1, y)
                if right and run_r is None:
                    run_r = y
                elif not right and run_r is not None:
                    seg_v.append(((x + 1) * TILE, run_r * TILE, y * TILE, 1))
                    run_r = None
                if left and run_l is None:
                    run_l = y
                elif not left and run_l is not None:
                    seg_v.append((x * TILE, run_l * TILE, y * TILE, -1))
                    run_l = None
        self.seg_h, self.seg_v = seg_h, seg_v

        # клетки стен у пустоты: точки проверки лежат чуть снаружи открытых сторон
        info = []
        for y in range(MAP_H):
            for x in range(MAP_W):
                if g[y][x] != WALL:
                    continue
                samples = []
                x0, y0 = x * TILE, y * TILE
                for f in (0.25, 0.5, 0.75):
                    if y > 0 and not blk(x, y - 1):
                        samples.append((x0 + f * TILE, y0 - 2))
                    if y + 1 < MAP_H and not blk(x, y + 1):
                        samples.append((x0 + f * TILE, y0 + TILE + 2))
                    if x > 0 and not blk(x - 1, y):
                        samples.append((x0 - 2, y0 + f * TILE))
                    if x + 1 < MAP_W and not blk(x + 1, y):
                        samples.append((x0 + TILE + 2, y0 + f * TILE))
                near_open = samples or any(
                    0 <= x + dx < MAP_W and 0 <= y + dy < MAP_H and not blk(x + dx, y + dy)
                    for dx in (-1, 1) for dy in (-1, 1))
                if near_open:
                    info.append((x, y, samples))
        self.wall_info = info
        self.vis_cache = None
        self.reveal_key = None

    def compute_visibility(self) -> list[tuple[float, float, float, float, bool]]:
        """Многоугольник видимости: лучи через концы близких отрезков стен."""
        px, py = self.player_x, self.player_y
        R = VIS_RANGE
        R2 = R * R
        hs, vs = [], []
        for y, xa, xb, side in self.seg_h:
            dy = py - y
            if dy * side <= 0 or abs(dy) > R:
                continue
            dx = xa - px if px < xa else (px - xb if px > xb else 0.0)
            if dx * dx + dy * dy <= R2:
                hs.append((y, xa, xb))
        for x, ya, yb, side in self.seg_v:
            dx = px - x
            if dx * side <= 0 or abs(dx) > R:
                continue
            dy = ya - py if py < ya else (py - yb if py > yb else 0.0)
            if dx * dx + dy * dy <= R2:
                vs.append((x, ya, yb))

        angles = [i * math.tau / 48 for i in range(48)]
        eps = 0.0004
        pts = set()
        for y, xa, xb in hs:
            pts.add((xa, y))
            pts.add((xb, y))
        for x, ya, yb in vs:
            pts.add((x, ya))
            pts.add((x, yb))
        atan2 = math.atan2
        for ex, ey in pts:
            a = atan2(ey - py, ex - px)
            angles.append(a - eps)
            angles.append(a + eps)
        angles = sorted(set(((a + math.pi) % math.tau) - math.pi for a in angles))

        poly = []
        cos, sin = math.cos, math.sin
        for a in angles:
            dx, dy = cos(a), sin(a)
            best = R
            if dy != 0.0:
                for y, xa, xb in hs:
                    t = (y - py) / dy
                    if 0.0 < t < best:
                        x = px + dx * t
                        if xa - 0.01 <= x <= xb + 0.01:
                            best = t
            if dx != 0.0:
                for x, ya, yb in vs:
                    t = (x - px) / dx
                    if 0.0 < t < best:
                        y = py + dy * t
                        if ya - 0.01 <= y <= yb + 0.01:
                            best = t
            poly.append((a, dx, dy, best, best < R - 0.5))
        return poly

    def build_darkness(self) -> tuple[Any, Any, list[float], list[float]]:
        """Build or reuse the cached darkness shape."""
        key = (round(self.player_x, 1), round(self.player_y, 1))
        if self.vis_cache is not None and self.vis_cache[0] == key:
            return self.vis_cache
        poly = self.compute_visibility()
        px, py = self.player_x, self.player_y
        pts, cols = [], []
        D = (4, 4, 8)
        clear_c = (*D, 0)
        solid = (*D, 255)
        n = len(poly)
        ring = []
        for a, dx, dy, dist, hit in poly:
            inner = (px + dx * dist, py + dy * dist)
            ic = solid if hit else clear_c
            mid_d = dist if hit else VIS_RANGE + VIS_FADE
            mid = (px + dx * mid_d, py + dy * mid_d)
            far = (px + dx * DARK_FAR, py + dy * DARK_FAR)
            ring.append((inner, ic, mid, far))
        for i in range(n):
            ia, ca, ma, fa = ring[i]
            ib, cb, mb, fb = ring[(i + 1) % n]
            pts += [ia, ib, mb, ia, mb, ma]
            cols += [ca, cb, solid, ca, solid, solid]
            pts += [ma, mb, fb, ma, fb, fa]
            cols += [solid] * 6
        shape = create_triangles_filled_with_colors(pts, cols)
        angs = [q[0] for q in poly]
        dists = [q[3] for q in poly]
        self.vis_cache = (key, shape, angs, dists)
        return self.vis_cache

    def point_visible(self, x: float, y: float) -> bool:
        """Лежит ли точка внутри многоугольника видимости."""
        _, _, angs, dists = self.vis_cache
        dx, dy = x - self.player_x, y - self.player_y
        d = math.hypot(dx, dy)
        if d > VIS_RANGE or not angs:
            return False
        a = math.atan2(dy, dx)
        i = bisect_left(angs, a)
        n = len(angs)
        return d <= max(dists[(i - 1) % n], dists[i % n]) + 1.5

    def draw_revealed_walls(self) -> None:
        """Стены рисуются поверх темноты только там, где их видно."""
        px, py = self.player_x, self.player_y
        lim = (VIS_RANGE + TILE) ** 2
        revealed = set()
        x0 = int(px // TILE) - 14
        x1 = int(px // TILE) + 15
        y0 = int(py // TILE) - 14
        y1 = int(py // TILE) + 15
        for x, y, samples in self.wall_info:
            if x < x0 or x > x1 or y < y0 or y > y1:
                continue
            cx, cy = (x + 0.5) * TILE - px, (y + 0.5) * TILE - py
            if cx * cx + cy * cy > lim:
                continue
            # Без сэмплов (замкнутая стена) не показываем: открытых сторон у неё нет,
            # а её место закроют соседние видимые клетки.
            for sx, sy in samples:
                if self.point_visible(sx, sy):
                    revealed.add((x, y))
                    break
        # Закрываем стыки: если у видимой стены есть сосед-стена, показываем и его.
        extra = set()
        for x, y in revealed:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < MAP_W and 0 <= ny < MAP_H and self.grid[ny][nx] in (WALL, DOOR):
                    if (nx - px // TILE) ** 2 + (ny - py // TILE) ** 2 < 15 ** 2:
                        extra.add((nx, ny))
        revealed |= extra
        key = frozenset(revealed)
        if key != self.reveal_key:
            lst = ShapeElementList()
            for x, y in sorted(revealed, key=lambda t: -t[1]):
                for sh in self.wall_tile_shapes(x, y):
                    lst.append(sh)
            self.reveal_list = lst
            self.reveal_key = key
        self.reveal_list.draw()

    def draw_darkness(self) -> None:
        """Draw darkness and nearby revealed walls."""
        self.build_darkness()[1].draw()
        self.draw_revealed_walls()

    def draw_patrol_routes(self) -> None:
        """Draw patrol routes for guards in nearby rooms."""
        for g in self.guards:
            if not g["alive"]:
                continue
            pts = g["patrol"]
            color = g["color"]
            for i in range(len(pts)):
                a = pts[i]
                b = pts[(i + 1) % len(pts)]
                if not (self.on_screen(a[0], a[1], 200) or self.on_screen(b[0], b[1], 200)):
                    continue
                dist = math.hypot(b[0] - a[0], b[1] - a[1])
                n = max(2, int(dist / 14))
                for k in range(0, n, 2):
                    t0, t1 = k / n, min(1.0, (k + 0.75) / n)
                    x0 = a[0] + (b[0] - a[0]) * t0
                    y0 = a[1] + (b[1] - a[1]) * t0
                    x1 = a[0] + (b[0] - a[0]) * t1
                    y1 = a[1] + (b[1] - a[1]) * t1
                    arcade.draw_line(x0, y0, x1, y1, tuple(int(c * 0.6) for c in color), 2)
            for x, y in pts:
                if self.on_screen(x, y, 100):
                    arcade.draw_circle_filled(x, y, 3, color)
