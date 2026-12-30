"""Procedural dungeon level generation and reachability helpers."""

from collections import deque
from typing import Any

from .config import *


class Room:
    """A rectangular room in the dungeon tile grid."""

    def __init__(self, cell: tuple[int, int], kind: str, w: int, h: int) -> None:
        """Implement __init__ behavior."""
        self.cell = cell
        self.kind = kind  # start / enemy / treasure / exit
        self.w = w
        self.h = h
        self.cx = cell[0] * CELL + CELL // 2
        self.cy = cell[1] * CELL + CELL // 2
        self.x0 = self.cx - w // 2
        self.y0 = self.cy - h // 2
        self.doors = []
        self.locked = False
        self.cleared = kind != "enemy"
        self.visited = False

    def inside(self, tx: int, ty: int, margin: int = 0) -> bool:
        """Return whether a tile lies inside the room bounds."""
        return (self.x0 + margin <= tx < self.x0 + self.w - margin and
                self.y0 + margin <= ty < self.y0 + self.h - margin)


def _random_path(length: int, rng: Any) -> list[tuple[int, int]]:
    """Implement _random_path behavior."""
    for _ in range(400):
        cur = (rng.randrange(GRID_W), rng.randrange(GRID_H))
        path = [cur]
        used = {cur}
        while len(path) < length:
            opts = [(cur[0] + dx, cur[1] + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                    if 0 <= cur[0] + dx < GRID_W and 0 <= cur[1] + dy < GRID_H
                    and (cur[0] + dx, cur[1] + dy) not in used]
            if not opts:
                break
            cur = rng.choice(opts)
            path.append(cur)
            used.add(cur)
        if len(path) >= length:
            return path
    return [(0, 0), (1, 0), (2, 0), (3, 0)]


def generate_level(tier: int, rng: Any) -> dict[str, Any]:
    """Возвращает dict: grid, rooms, links, start, exit_room."""
    grid = [[WALL] * MAP_W for _ in range(MAP_H)]
    length = min(5 + tier, 12)
    path = _random_path(length, rng)
    cells = list(path)
    kinds = {}
    links = set()
    for a, b in zip(path, path[1:]):
        links.add(frozenset((a, b)))

    # боковые комнаты (сокровищницы)
    branches = min(3, 1 + tier // 2)
    for _ in range(branches):
        cand = []
        for c in path[1:-1]:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = (c[0] + dx, c[1] + dy)
                if 0 <= n[0] < GRID_W and 0 <= n[1] < GRID_H and n not in cells:
                    cand.append((c, n))
        if not cand:
            break
        c, n = rng.choice(cand)
        cells.append(n)
        kinds[n] = "treasure"
        links.add(frozenset((c, n)))

    # дополнительные связи между соседними комнатами
    for c in cells:
        for dx, dy in ((1, 0), (0, 1)):
            n = (c[0] + dx, c[1] + dy)
            if n in cells and frozenset((c, n)) not in links:
                if kinds.get(c) != "treasure" and kinds.get(n) != "treasure" and rng.random() < 0.25:
                    links.add(frozenset((c, n)))

    kinds[path[0]] = "start"
    kinds[path[-1]] = "exit"
    for c in path[1:-1]:
        kinds.setdefault(c, "enemy")

    rooms = {}
    for c in cells:
        kind = kinds[c]
        if kind in ("start", "exit"):
            w = h = 11
        else:
            w = rng.choice([9, 11, 13, 15])
            h = rng.choice([9, 11, 13])
        rooms[c] = Room(c, kind, w, h)

    for r in rooms.values():
        for y in range(r.y0, r.y0 + r.h):
            for x in range(r.x0, r.x0 + r.w):
                grid[y][x] = FLOOR

    corridors = []
    for link in links:
        a, b = sorted(link)
        ra, rb = rooms[a], rooms[b]
        if a[1] == b[1]:  # горизонтальный коридор
            xa = ra.x0 + ra.w
            xb = rb.x0 - 1
            for x in range(xa, xb + 1):
                for y in range(ra.cy - CORRIDOR_HALF, ra.cy + CORRIDOR_HALF + 1):
                    grid[y][x] = FLOOR
            ra.doors += [(xa, y) for y in range(ra.cy - 1, ra.cy + 2)]
            rb.doors += [(xb, y) for y in range(rb.cy - 1, rb.cy + 2)]
            corridors.append((a, b, xa, ra.cy - 1, xb, ra.cy + 1))
        else:  # вертикальный коридор
            ya = ra.y0 + ra.h
            yb = rb.y0 - 1
            for y in range(ya, yb + 1):
                for x in range(ra.cx - CORRIDOR_HALF, ra.cx + CORRIDOR_HALF + 1):
                    grid[y][x] = FLOOR
            ra.doors += [(x, ya) for x in range(ra.cx - 1, ra.cx + 2)]
            rb.doors += [(x, yb) for x in range(rb.cx - 1, rb.cx + 2)]
            corridors.append((a, b, ra.cx - 1, ya, ra.cx + 1, yb))

    # у верхней/правой клетки rb может быть a>b; дверь в rb была посчитана выше
    # корректно за счёт sorted(link) и порядка клеток.

    # препятствия и ловушки только в четырёх углах комнаты, крест через центр свободен
    for r in rooms.values():
        if r.kind in ("start", "exit"):
            continue
        quad = []
        for y in range(r.y0 + 1, r.y0 + r.h - 1):
            for x in range(r.x0 + 1, r.x0 + r.w - 1):
                if abs(x - r.cx) >= 3 and abs(y - r.cy) >= 3:
                    quad.append((x, y))
        rng.shuffle(quad)
        if r.kind == "enemy":
            crates = rng.randint(2, 5)
            for x, y in quad[:crates]:
                grid[y][x] = WALL
            rest = quad[crates:]
            n_spike = min(6, 2 + tier)
            n_lava = min(6, tier * 2)
            n_fall = min(6, 1 + tier)
            i = 0
            for t, n in ((SPIKE, n_spike), (LAVA, n_lava), (FALLING, n_fall)):
                for x, y in rest[i:i + n]:
                    grid[y][x] = t
                i += n

    return {"grid": grid, "rooms": rooms, "links": links, "path": path,
            "corridors": corridors}


def reachable(grid: list[list[int]], start: tuple[int, int],
              goal: tuple[int, int]) -> bool:
    """Implement reachable behavior."""
    q = deque([start])
    seen = {start}
    while q:
        x, y = q.popleft()
        if (x, y) == goal:
            return True
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if (0 <= nx < MAP_W and 0 <= ny < MAP_H and (nx, ny) not in seen
                    and grid[ny][nx] not in (WALL, LAVA)):
                seen.add((nx, ny))
                q.append((nx, ny))
    return False

# ============================================================================
# Игровой экран
# ============================================================================
