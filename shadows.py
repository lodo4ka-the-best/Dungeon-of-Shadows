"""Тени / line-of-sight для игры."""
import math
import arcade

SHADOW_LENGTH = 2000.0


def normalize_angle(angle: float) -> float:
    while angle > math.pi:
        angle -= 2 * math.pi
    while angle < -math.pi:
        angle += 2 * math.pi
    return angle


def get_rect_shadow_polygon(player_pos, rect_center, width, height):
    px, py = player_pos
    cx, cy = rect_center
    hw, hh = width / 2, height / 2

    corners = [
        (cx - hw, cy - hh),
        (cx + hw, cy - hh),
        (cx + hw, cy + hh),
        (cx - hw, cy + hh),
    ]

    base_angle = math.atan2(cy - py, cx - px)
    min_diff, max_diff = float("inf"), float("-inf")
    left_corner = right_corner = corners[0]
    left_angle = right_angle = base_angle

    for vx, vy in corners:
        angle = math.atan2(vy - py, vx - px)
        diff = normalize_angle(angle - base_angle)
        if diff < min_diff:
            min_diff = diff
            right_corner = (vx, vy)
            right_angle = angle
        if diff > max_diff:
            max_diff = diff
            left_corner = (vx, vy)
            left_angle = angle

    far_left = (
        left_corner[0] + SHADOW_LENGTH * math.cos(left_angle),
        left_corner[1] + SHADOW_LENGTH * math.sin(left_angle),
    )
    far_right = (
        right_corner[0] + SHADOW_LENGTH * math.cos(right_angle),
        right_corner[1] + SHADOW_LENGTH * math.sin(right_angle),
    )
    return [left_corner, far_left, far_right, right_corner]


def get_circle_shadow_polygon(player_pos, circle_center, radius):
    px, py = player_pos
    cx, cy = circle_center
    dx, dy = cx - px, cy - py
    dist = math.hypot(dx, dy)
    if dist <= radius:
        return []

    center_angle = math.atan2(dy, dx)
    tangent_offset = math.asin(radius / dist)
    a1, a2 = center_angle - tangent_offset, center_angle + tangent_offset
    tangent_dist = math.sqrt(dist**2 - radius**2)

    t1 = (px + tangent_dist * math.cos(a1), py + tangent_dist * math.sin(a1))
    t2 = (px + tangent_dist * math.cos(a2), py + tangent_dist * math.sin(a2))
    far_1 = (px + SHADOW_LENGTH * math.cos(a1), py + SHADOW_LENGTH * math.sin(a1))
    far_2 = (px + SHADOW_LENGTH * math.cos(a2), py + SHADOW_LENGTH * math.sin(a2))
    return [t1, far_1, far_2, t2]


def draw_shadows(player_pos, rect_walls, circle_obstacles=(), color=(0, 0, 0, 200)):
    """Вызывать в on_draw ПОСЛЕ пола, но ДО стен."""
    for wall in rect_walls:
        poly = get_rect_shadow_polygon(
            player_pos,
            (wall.center_x, wall.center_y),
            wall.width,
            wall.height,
        )
        if poly:
            arcade.draw_polygon_filled(poly, color)

    for column in circle_obstacles:
        poly = get_circle_shadow_polygon(
            player_pos,
            (column.center_x, column.center_y),
            column.width / 2,
        )
        if poly:
            arcade.draw_polygon_filled(poly, color)