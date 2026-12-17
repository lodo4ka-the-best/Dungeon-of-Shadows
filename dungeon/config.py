"""
Dungeon of Shadows — 2D top-down в духе Soul Knight (Arcade 3.x).

Генератор уровней устроен как в Soul Knight:
  * комнаты стоят на крупной сетке, центры соседних комнат на одинаковом расстоянии;
  * комнаты соединены прямыми коридорами шириной 3 клетки с дверями;
  * путь вход -> выход идёт случайным обходом, от него отходят боковые комнаты;
  * вход в боевую комнату запирает двери, пока все охранники не побеждены;
  * есть стартовая комната, боевые, сокровищницы и комната выхода с порталом.

Управление:
    WASD / стрелки  — ходьба (только 4 направления)
    Мышь            — прицел
    ЛКМ / Пробел    — атака
    ПКМ             — граната
    Q               — нож / пистолет
    F               — тип гранаты
    R               — перезапуск уровня
    H               — скрыть подсказки
    ENTER           — меню контрактов после победы или смерти
"""

import math
import random
from bisect import bisect_left
from collections import deque

import arcade
from PIL import Image, ImageDraw
from arcade.shape_list import ShapeElementList, create_polygon, create_triangles_filled_with_colors

# Настройки
SCREEN_WIDTH = 1280
SCREEN_HEIGHT = 720
SCREEN_TITLE = "Dungeon of Shadows"

TILE = 40
CELL = 24  # расстояние между центрами комнат (в клетках)
GRID_W = 5
GRID_H = 5
MAP_W = GRID_W * CELL
MAP_H = GRID_H * CELL
CORRIDOR_HALF = 1  # коридор шириной 3 клетки

FLOOR, WALL, LAVA, SPIKE, FALLING, DOOR = 0, 1, 2, 3, 4, 5

PLAYER_SPEED = 190.0
PLAYER_RADIUS = 12.0
PLAYER_MAX_HP = 6
PLAYER_INVULN = 0.85

GUARD_RADIUS = 12.0
GUARD_HP = 3
GUARD_SPEED = 75.0
GUARD_VIEW_DIST = 360.0
GUARD_FOV = math.radians(80.0)
GUARD_SHOOT_CD = 1.2
GUARD_BULLET_SPEED = 420.0

BACKSTAB_IMMUNE = {"machinegunner", "sniper", "juggernaut", "boss1", "boss2"}

GUARD_CLASSES = {
    "grunt": dict(hp=3, speed=75, view=360, fov=80, cd=1.2, dmg=1, bspeed=420,
                  color=(205, 70, 70), scale=1.0, name="Пехотинец"),
    "machinegunner": dict(hp=4, speed=60, view=420, fov=90, cd=0.5, dmg=1, bspeed=470,
                          color=(225, 145, 65), scale=1.0, name="Пулемётчик"),
    "sniper": dict(hp=3, speed=40, view=650, fov=42, cd=2.0, dmg=2, bspeed=900,
                   color=(90, 150, 230), scale=1.0, name="Снайпер"),
    "juggernaut": dict(hp=10, speed=40, view=340, fov=100, cd=0.9, dmg=2, bspeed=360,
                       color=(155, 95, 205), scale=1.35, name="Джаггернаут"),
    "boss1": dict(hp=24, speed=45, view=500, fov=110, cd=0.7, dmg=2, bspeed=400,
                  color=(230, 90, 40), scale=1.9, name="Босс: Мясник"),
    "boss2": dict(hp=30, speed=50, view=560, fov=120, cd=0.9, dmg=2, bspeed=460,
                  color=(175, 85, 235), scale=2.0, name="Босс: Страж"),
}

KNIFE_RANGE = 52.0
KNIFE_ARC = math.radians(60.0)
KNIFE_DAMAGE = 2
KNIFE_CD = 0.35
PISTOL_CD = 0.45
PISTOL_SPEED = 760.0
PISTOL_RANGE = 560.0

VIS_RANGE = 560.0  # дальность обзора
VIS_FADE = 150.0  # мягкий край темноты
DARK_FAR = 1300.0

BG = (10, 10, 16)
FLOOR_A = (58, 63, 88)
FLOOR_B = (52, 57, 81)
WALL_BASE = (30, 32, 50)
WALL_FACE = (76, 83, 116)
WALL_EDGE = (104, 112, 150)
LAVA_COLOR = (214, 70, 28)
SPIKE_COLOR = (200, 205, 220)
GATE_COLOR = (150, 70, 70)
PLAYER_COLOR = (90, 170, 255)
PLAYER_EDGE = (30, 70, 140)
GUARD_COLOR = (205, 70, 70)
GUARD_EDGE = (110, 28, 28)
COIN_COLOR = (250, 200, 60)
MEDKIT_COLOR = (80, 215, 125)
KEY_COLOR = (250, 225, 90)
GRENADE_COLOR = (110, 175, 235)
PORTAL_COLOR = (150, 110, 255)
TEXT = (225, 222, 235)


def angle_diff(a, b):
    d = a - b
    while d > math.pi:
        d -= 2 * math.pi
    while d < -math.pi:
        d += 2 * math.pi
    return d


CONTRACTS = [
    {"name": "Рутина", "cost": 0, "add": 1, "mult": 1.0, "color": (90, 170, 255),
     "desc": "Обычная зачистка. Бесплатно, стандартная награда."},
    {"name": "Налёт", "cost": 60, "add": 2, "mult": 1.6, "color": (240, 190, 70),
     "desc": "Больше охраны и ловушек. Награда за уровень x1.6."},
    {"name": "Кошмар", "cost": 150, "add": 4, "mult": 2.8, "color": (225, 80, 80),
     "desc": "Сильно больше охраны, лавы и шипов. Награда x2.8."},
]
