"""Все константы игры. Меняй здесь — не трогая логику."""

# Окно
SCREEN_WIDTH = 1024
SCREEN_HEIGHT = 768
SCREEN_TITLE = "Проклятие Чёрного Донжона"
BACKGROUND_COLOR = (20, 15, 12)

# Тайлы
TILE_SIZE = 64

# Скорости (ПИКСЕЛЕЙ В СЕКУНДУ)
PLAYER_SPEED = 200
ENEMY_SPEED = 70

# Поворот
# Максимальная скорость поворота спрайта в градусах за секунду.
# 720 = полный оборот за 0.5 сек. 360 = вальяжно, 1080 = резко.
PLAYER_TURN_SPEED = 720.0

# Вкл/выкл врагов
# False — на карте не спавнятся враги (буквы E игнорируются).
# True  — вернуть врагов и всю боевую логику обратно.
ENEMIES_ENABLED = False

# Масштабы спрайтов (хитбокс = 64 * scale)
PLAYER_SCALE = 0.75
ENEMY_SCALE = 0.75

# Боевая система
PLAYER_MAX_HEALTH = 100
PLAYER_ATTACK_DAMAGE = 25
PLAYER_ATTACK_RANGE = 80
PLAYER_ATTACK_COOLDOWN = 0.4
PLAYER_KNOCKBACK = 22

ENEMY_MAX_HEALTH = 30
ENEMY_CONTACT_DAMAGE = 10
ENEMY_DAMAGE_COOLDOWN = 0.8
ENEMY_DETECTION_RANGE = 600

# Эффекты
SLASH_LIFETIME = 0.15

# Миникарта
MINIMAP_CELL = 5
MINIMAP_MARGIN = 15

# костыль
TURN_ANGLE_SIGN = -1

# Камера
CAMERA_ZOOM = 1.6   # 1.0 - стандарт

# Видимость (туман войны)
VISIBILITY_RADIUS = 8   # радиус обзора в тайлах

# Анимация
PLAYER_ANIM_FRAME_TIME = 0.11   # секунд на кадр (≈0.44с на полный цикл)

# Режим управления
# "wasd"   — WASD/стрелки двигают, спрайт смотрит по направлению движения
# "mouse"  — рыцарь идёт за курсором, смотрит на курсор (как Diablo)
# "hybrid" — WASD двигают, но спрайт всегда смотрит на курсор (twin-stick)
CONTROL_MODE = "hybrid"

# Мёртвая зона у курсора для режима "mouse" (в пикселях)
MOUSE_DEADZONE = 8

# Расстояние, ближе которого "mouse" начинает замедлять шаг
MOUSE_SLOW_RADIUS = 60

# ---- Плечи ----
# Плечи — отдельные объекты вокруг тела, не часть хитбокса.
SHOULDER_RADIUS = 18          # расстояние от центра тела до центра плеча, px
SHOULDER_DRAW_RADIUS = 6      # радиус кружка плеча при отрисовке, px
SHOULDER_HIT_RADIUS = 5       # радиус "щупа" проверки столкновения, px
SHOULDER_FLEX_MAX = 70        # макс. отклонение плеча от нормали, градусов
SHOULDER_FLEX_SPEED = 240     # скорость отклонения/возврата, град/сек
SHOULDER_FLEX_STEP = 5        # шаг перебора углов при поиске свободной позиции

