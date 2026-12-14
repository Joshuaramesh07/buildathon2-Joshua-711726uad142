"""
TAG — Poki-Style Local 2/3/4-Player Platformer Tag (Waddle Penguins HD)
-----------------------------------------------------------------------
Controls:
  Player 1 (Blue):   W (Jump), A / D (Move)
  Player 2 (Red):    Up (Jump), Left / Right (Move)
  Player 3 (Yellow): I (Jump), J / L (Move)
  Player 4 (Green):  T (Jump), F / H (Move)
  P: Pause  |  R: Rematch  |  ESC: Back / Quit
"""

import math
import random
import sys
import pygame

# ── HD Window & Physics ────────────────────────────────────────────────────────
SCREEN_W, SCREEN_H = 1280, 720
ARENA_L, ARENA_R, ARENA_B = 40, SCREEN_W - 40, SCREEN_H - 30
FPS = 60

GRAVITY = 1620.0
MOVE_SPEED = 275.0
JUMP_VEL = -690.0
JUMP_PAD_VEL = -1060.0
HEAD_BOUNCE_FACTOR = 0.35
MIN_HEAD_BOUNCE = 130.0
COYOTE_TIME = 0.09
TAG_COOLDOWN = 0.65
PORTAL_RECHARGE = 5.5

# ── Shared Colors ──────────────────────────────────────────────────────────────
WHITE = (255, 255, 255)
DARK = (24, 38, 52)
PENGUIN_BODY = (42, 54, 72)
PENGUIN_OUTLINE = (22, 30, 44)
PENGUIN_BELLY = (246, 250, 255)
BEAK_ORANGE = (255, 154, 42)
BEAK_DARK = (214, 108, 22)
SWEAT_CYAN = (120, 224, 255)
GOLD = (255, 214, 82)
GOLD_DARK = (196, 146, 32)
PORTAL_YELLOW = (255, 224, 54)
PORTAL_RING = (255, 246, 170)

MENU_PANEL = (176, 102, 196)
MENU_PANEL_DARK = (132, 68, 154)
MAP_BG = (50, 142, 180)
BTN_RED = (232, 68, 62)
BTN_YELLOW = (246, 206, 42)
BTN_GREEN = (28, 202, 76)

GEAR_COLORS = [
    (46, 148, 248),  # P1 Blue
    (238, 64, 64),   # P2 Red
    (250, 204, 42),  # P3 Yellow
    (44, 198, 92),   # P4 Green
]
GEAR_DARK = [
    (26, 98, 190),
    (178, 36, 40),
    (198, 146, 18),
    (24, 142, 60),
]
GEAR_LIGHT = [
    (132, 198, 255),
    (255, 146, 146),
    (255, 236, 140),
    (134, 236, 162),
]
PLAYER_NAMES = ["Blue", "Red", "Yellow", "Green"]
PLAYER_CONTROLS = [
    {"left": pygame.K_a, "right": pygame.K_d, "jump": pygame.K_w},
    {"left": pygame.K_LEFT, "right": pygame.K_RIGHT, "jump": pygame.K_UP},
    {"left": pygame.K_j, "right": pygame.K_l, "jump": pygame.K_i},
    {"left": pygame.K_f, "right": pygame.K_h, "jump": pygame.K_t},
]

# ── Ice Land Palette ───────────────────────────────────────────────────────────
ICE_BORDER = (164, 174, 252)
ICE_SKY_TOP = (176, 186, 255)
ICE_SKY_BOT = (154, 166, 246)
ICE_MTN_LIGHT = (212, 220, 255)
ICE_MTN_MID = (156, 168, 240)
ICE_PLAT_TOP = (236, 242, 255)
ICE_PLAT_BODY = (174, 188, 252)
ICE_PLAT_LINE = (138, 154, 232)
ICE_TREE_TRUNK = (122, 134, 212)
ICE_TREE_LEAF = (196, 206, 255)

# ── Jungle Palette ─────────────────────────────────────────────────────────────
JUNGLE_BORDER = (255, 84, 140)
JUNGLE_SKY_TOP = (56, 154, 255)
JUNGLE_SKY_BOT = (118, 224, 252)
JUNGLE_PLAT_TOP = (58, 224, 86)
JUNGLE_PLAT_BODY = (238, 42, 118)
JUNGLE_TRUNK = (196, 18, 92)
JUNGLE_LEAF = (22, 228, 86)


# ── Helpers ────────────────────────────────────────────────────────────────────
def draw_outlined_text(
    surface: pygame.Surface,
    text: str,
    font: pygame.font.Font,
    color: tuple[int, int, int],
    outline: tuple[int, int, int],
    center: tuple[int, int],
    thickness: int = 3,
) -> None:
    base = font.render(text, True, color)
    out = font.render(text, True, outline)
    rect = base.get_rect(center=center)
    for dx in range(-thickness, thickness + 1):
        for dy in range(-thickness, thickness + 1):
            if dx * dx + dy * dy <= thickness * thickness + 1:
                surface.blit(out, rect.move(dx, dy))
    surface.blit(base, rect)


def draw_gradient(
    surface: pygame.Surface,
    top: tuple[int, int, int],
    bot: tuple[int, int, int],
) -> None:
    h = surface.get_height()
    w = surface.get_width()
    for y in range(h):
        t = y / max(1, h - 1)
        c = (
            int(top[0] + (bot[0] - top[0]) * t),
            int(top[1] + (bot[1] - top[1]) * t),
            int(top[2] + (bot[2] - top[2]) * t),
        )
        pygame.draw.line(surface, c, (0, y), (w, y))


# ── Scalable High-Quality Penguin Renderer ─────────────────────────────────────
def draw_penguin(
    surface: pygame.Surface,
    cx: int,
    bottom: int,
    idx: int,
    facing: int = 1,
    is_it: bool = False,
    stress: float = 0.65,
    walk_phase: float = 0.0,
    elapsed: float = 0.0,
    scale: float = 1.0,
    show_pointer: bool = False,
    tag_cd: float = 0.0,
) -> None:
    s = scale
    gear_c = GEAR_COLORS[idx]
    gear_d = GEAR_DARK[idx]
    lw = max(1, round(2 * s))

    if show_pointer and is_it:
        bob = int(3.5 * s * math.sin(elapsed * 10))
        tip_y = bottom - int(50 * s) + bob
        tri = [
            (cx, tip_y),
            (cx - int(8 * s), tip_y - int(11 * s)),
            (cx + int(8 * s), tip_y - int(11 * s)),
        ]
        tri_color = (255, 180, 180) if tag_cd > 0 else WHITE
        pygame.draw.polygon(surface, tri_color, tri)

    step = int(3 * s * math.sin(walk_phase))
    pygame.draw.ellipse(
        surface, BEAK_ORANGE,
        (cx - int(11 * s), bottom - int(5 * s) + max(0, step), int(9 * s), int(6 * s)),
    )
    pygame.draw.ellipse(
        surface, BEAK_ORANGE,
        (cx + int(2 * s), bottom - int(5 * s) + max(0, -step), int(9 * s), int(6 * s)),
    )

    flap = int(4 * s * math.sin(walk_phase * 1.4)) if walk_phase != 0.0 else 0
    wing_l = [
        (cx - int(13 * s), bottom - int(22 * s)),
        (cx - int(21 * s), bottom - int(15 * s) - flap),
        (cx - int(15 * s), bottom - int(10 * s) - flap),
    ]
    wing_r = [
        (cx + int(13 * s), bottom - int(22 * s)),
        (cx + int(21 * s), bottom - int(15 * s) + flap),
        (cx + int(15 * s), bottom - int(10 * s) + flap),
    ]
    pygame.draw.polygon(surface, PENGUIN_BODY, wing_l)
    pygame.draw.polygon(surface, PENGUIN_BODY, wing_r)
    pygame.draw.polygon(surface, PENGUIN_OUTLINE, wing_l, lw)
    pygame.draw.polygon(surface, PENGUIN_OUTLINE, wing_r, lw)

    body_rect = pygame.Rect(cx - int(14 * s), bottom - int(33 * s), int(28 * s), int(30 * s))
    pygame.draw.ellipse(surface, PENGUIN_BODY, body_rect)
    pygame.draw.ellipse(surface, PENGUIN_OUTLINE, body_rect, lw)

    belly_rect = pygame.Rect(
        cx - int(10 * s) + int(facing * 2 * s),
        bottom - int(24 * s),
        int(20 * s),
        int(20 * s),
    )
    pygame.draw.ellipse(surface, PENGUIN_BELLY, belly_rect)

    scarf_y = bottom - int(22 * s)
    scarf_rect = pygame.Rect(cx - int(12 * s), scarf_y, int(24 * s), int(6 * s))
    pygame.draw.rect(surface, gear_c, scarf_rect, border_radius=max(2, int(3 * s)))
    pygame.draw.rect(surface, gear_d, scarf_rect, width=max(1, round(s)), border_radius=max(2, int(3 * s)))

    tail_wave = int(2.5 * s * math.sin(elapsed * 10 + idx))
    if facing > 0:
        tail = [
            (cx - int(10 * s), scarf_y + int(2 * s)),
            (cx - int(21 * s), scarf_y + int(4 * s) + tail_wave),
            (cx - int(19 * s), scarf_y + int(9 * s) + tail_wave),
            (cx - int(9 * s), scarf_y + int(6 * s)),
        ]
    else:
        tail = [
            (cx + int(10 * s), scarf_y + int(2 * s)),
            (cx + int(21 * s), scarf_y + int(4 * s) + tail_wave),
            (cx + int(19 * s), scarf_y + int(9 * s) + tail_wave),
            (cx + int(9 * s), scarf_y + int(6 * s)),
        ]
    pygame.draw.polygon(surface, gear_c, tail)
    pygame.draw.polygon(surface, gear_d, tail, max(1, round(s)))

    beanie_rect = pygame.Rect(cx - int(13 * s), bottom - int(41 * s), int(26 * s), int(15 * s))
    pygame.draw.ellipse(surface, gear_c, beanie_rect)
    pygame.draw.ellipse(surface, gear_d, beanie_rect, lw)

    cuff_rect = pygame.Rect(cx - int(14 * s), bottom - int(34 * s), int(28 * s), int(6 * s))
    pygame.draw.rect(surface, gear_c, cuff_rect, border_radius=max(2, int(3 * s)))
    pygame.draw.rect(surface, gear_d, cuff_rect, width=max(1, round(s)), border_radius=max(2, int(3 * s)))

    pom_r = max(3, int(5 * s))
    pygame.draw.circle(surface, WHITE, (cx, bottom - int(43 * s)), pom_r)
    pygame.draw.circle(surface, (196, 210, 232), (cx, bottom - int(43 * s)), pom_r, max(1, round(s)))

    ey = bottom - int(26 * s)
    ox = int(facing * 2 * s)
    eye_r = max(3, int(4 * s))
    pupil_r = max(1, int(1.5 * s))
    pygame.draw.circle(surface, WHITE, (cx - int(5 * s) + ox, ey), eye_r)
    pygame.draw.circle(surface, WHITE, (cx + int(5 * s) + ox, ey), eye_r)
    pygame.draw.circle(surface, DARK, (cx - int(5 * s) + ox + int(facing * s), ey), pupil_r)
    pygame.draw.circle(surface, DARK, (cx + int(5 * s) + ox + int(facing * s), ey), pupil_r)

    if is_it:
        pygame.draw.line(surface, PENGUIN_OUTLINE, (cx - int(9 * s) + ox, ey - int(6 * s)), (cx - int(2 * s) + ox, ey - int(3 * s)), lw)
        pygame.draw.line(surface, PENGUIN_OUTLINE, (cx + int(9 * s) + ox, ey - int(6 * s)), (cx + int(2 * s) + ox, ey - int(3 * s)), lw)
    else:
        pygame.draw.line(surface, PENGUIN_OUTLINE, (cx - int(9 * s) + ox, ey - int(3 * s)), (cx - int(2 * s) + ox, ey - int(6 * s)), lw)
        pygame.draw.line(surface, PENGUIN_OUTLINE, (cx + int(9 * s) + ox, ey - int(3 * s)), (cx + int(2 * s) + ox, ey - int(6 * s)), lw)

    bx = cx + ox + int(facing * 2 * s)
    if stress > 0.72 or is_it:
        pygame.draw.polygon(surface, BEAK_ORANGE, [(bx - int(4 * s), ey + int(2 * s)), (bx + int(4 * s), ey + int(2 * s)), (bx, ey + int(7 * s))])
        pygame.draw.circle(surface, (168, 38, 48), (bx, ey + int(4 * s)), max(1, int(2 * s)))
    else:
        pygame.draw.polygon(surface, BEAK_ORANGE, [(bx - int(4 * s), ey + int(2 * s)), (bx + int(4 * s), ey + int(2 * s)), (bx, ey + int(6 * s))])
        pygame.draw.line(surface, BEAK_DARK, (bx - int(3 * s), ey + int(3 * s)), (bx + int(3 * s), ey + int(3 * s)), max(1, round(s)))

    drop_bob = int(2 * s * math.sin(elapsed * 14 + idx))
    sx = cx - int(facing * 10 * s)
    sy = bottom - int(31 * s) + drop_bob
    pygame.draw.polygon(surface, SWEAT_CYAN, [(sx, sy - int(4 * s)), (sx - int(2 * s), sy + int(1 * s)), (sx + int(2 * s), sy + int(1 * s))])
    pygame.draw.circle(surface, SWEAT_CYAN, (sx, sy + int(1 * s)), max(2, int(2 * s)))


# ── Home Screen Towers & Hanging Portrait Flags ────────────────────────────────
def draw_home_tower_and_flag(
    surface: pygame.Surface,
    cx: int,
    tower_top_y: int,
    idx: int,
    facing: int,
    elapsed: float,
    font_tag: pygame.font.Font,
) -> None:
    flag_w = 138
    flag_bottom = tower_top_y + 42
    sway = int(5 * math.sin(elapsed * 2.2 + idx * 1.1))
    gear_c = GEAR_COLORS[idx]
    gear_d = GEAR_DARK[idx]
    gear_l = GEAR_LIGHT[idx]

    banner_pts = [
        (cx - flag_w // 2, 0),
        (cx + flag_w // 2, 0),
        (cx + flag_w // 2 + sway, flag_bottom),
        (cx + sway, flag_bottom - 28),
        (cx - flag_w // 2 + sway, flag_bottom),
    ]
    shadow_pts = [(px + 6, py + 4) for px, py in banner_pts]
    shadow_surf = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
    pygame.draw.polygon(shadow_surf, (18, 36, 68, 55), shadow_pts)
    surface.blit(shadow_surf, (0, 0))

    pygame.draw.polygon(surface, gear_c, banner_pts)
    pygame.draw.polygon(surface, gear_d, banner_pts, 4)

    pygame.draw.line(surface, GOLD, (cx - flag_w // 2 + 10, 12), (cx - flag_w // 2 + 10 + sway, flag_bottom - 14), 3)
    pygame.draw.line(surface, GOLD, (cx + flag_w // 2 - 10, 12), (cx + flag_w // 2 - 10 + sway, flag_bottom - 14), 3)

    pygame.draw.rect(surface, GOLD_DARK, (cx - flag_w // 2 - 10, 0, flag_w + 20, 12), border_radius=4)
    pygame.draw.rect(surface, GOLD, (cx - flag_w // 2 - 8, 2, flag_w + 16, 6), border_radius=3)

    emblem_cx = cx + sway // 2
    emblem_cy = tower_top_y - 165
    pygame.draw.circle(surface, gear_d, (emblem_cx, emblem_cy), 56)
    pygame.draw.circle(surface, WHITE, (emblem_cx, emblem_cy), 51)
    pygame.draw.circle(surface, gear_l, (emblem_cx, emblem_cy), 47)

    draw_penguin(
        surface,
        cx=emblem_cx,
        bottom=emblem_cy + 40,
        idx=idx,
        facing=facing,
        is_it=(idx == 1),
        stress=0.85,
        walk_phase=0.0,
        elapsed=elapsed,
        scale=2.05,
        show_pointer=False,
    )

    draw_outlined_text(surface, f"P{idx + 1}", font_tag, WHITE, gear_d, (emblem_cx, emblem_cy - 76), 2)

    tower_w = 112
    tower_h = SCREEN_H - tower_top_y
    tower_rect = pygame.Rect(cx - tower_w // 2, tower_top_y, tower_w, tower_h)

    pygame.draw.rect(surface, (112, 134, 174), tower_rect)
    pygame.draw.rect(surface, (92, 112, 152), (tower_rect.right - 22, tower_top_y, 22, tower_h))
    pygame.draw.rect(surface, (140, 162, 202), (tower_rect.left, tower_top_y, 14, tower_h))

    for row_y in range(tower_top_y + 28, SCREEN_H, 26):
        pygame.draw.line(surface, (86, 106, 146), (tower_rect.left + 4, row_y), (tower_rect.right - 4, row_y), 2)
        offset = 24 if ((row_y // 26) % 2 == 0) else 44
        pygame.draw.line(surface, (86, 106, 146), (tower_rect.left + offset, row_y), (tower_rect.left + offset, row_y + 26), 2)

    pygame.draw.rect(surface, gear_c, (tower_rect.left - 4, tower_top_y + 10, tower_w + 8, 10), border_radius=3)
    pygame.draw.rect(surface, gear_d, (tower_rect.left - 4, tower_top_y + 10, tower_w + 8, 10), 2, border_radius=3)

    cap_rect = pygame.Rect(tower_rect.left - 10, tower_top_y - 4, tower_w + 20, 16)
    pygame.draw.rect(surface, (232, 240, 255), cap_rect, border_radius=5)
    pygame.draw.rect(surface, (134, 154, 196), cap_rect, 2, border_radius=5)
    pygame.draw.rect(surface, (66, 84, 122), tower_rect, 3)

    draw_penguin(
        surface,
        cx=cx,
        bottom=tower_top_y - 4,
        idx=idx,
        facing=facing,
        is_it=(idx == 1),
        stress=0.8,
        walk_phase=0.0,
        elapsed=elapsed,
        scale=1.25,
        show_pointer=True,
    )


# ── Arena Elements ─────────────────────────────────────────────────────────────
class Ramp:
    THICKNESS = 12

    def __init__(self, x1: float, y1: float, x2: float, y2: float) -> None:
        if x1 > x2:
            x1, y1, x2, y2 = x2, y2, x1, y1
        self.x1, self.y1 = x1, y1
        self.x2, self.y2 = x2, y2

    def surface_y(self, x: float) -> float:
        t = max(0.0, min(1.0, (x - self.x1) / max(1.0, self.x2 - self.x1)))
        return self.y1 + t * (self.y2 - self.y1)

    def draw(self, surface: pygame.Surface, theme: str) -> None:
        top_c = ICE_PLAT_TOP if theme == "ice" else JUNGLE_PLAT_TOP
        body_c = ICE_PLAT_BODY if theme == "ice" else JUNGLE_PLAT_BODY
        line_c = ICE_PLAT_LINE if theme == "ice" else (180, 26, 86)

        pts_body = [
            (self.x1, self.y1),
            (self.x2, self.y2),
            (self.x2, self.y2 + self.THICKNESS),
            (self.x1, self.y1 + self.THICKNESS),
        ]
        pygame.draw.polygon(surface, body_c, pts_body)
        pygame.draw.line(surface, top_c, (self.x1, self.y1 + 1), (self.x2, self.y2 + 1), 4)
        pygame.draw.line(surface, line_c, (self.x1, self.y1 + self.THICKNESS), (self.x2, self.y2 + self.THICKNESS), 2)


class Particle:
    def __init__(
        self,
        x: float,
        y: float,
        color: tuple[int, int, int],
        vx: float | None = None,
        vy: float | None = None,
        radius: int | None = None,
    ) -> None:
        ang = random.uniform(0, math.tau)
        spd = random.uniform(75, 250)
        self.x, self.y = x, y
        self.vx = math.cos(ang) * spd if vx is None else vx
        self.vy = math.sin(ang) * spd if vy is None else vy
        self.color = color
        self.life = random.uniform(0.24, 0.46)
        self.max_life = self.life
        self.r = random.randint(3, 5) if radius is None else radius

    def update(self, dt: float) -> None:
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += 440 * dt
        self.life -= dt

    def draw(self, surface: pygame.Surface) -> None:
        if self.life > 0:
            r = max(1, int(self.r * (self.life / self.max_life)))
            pygame.draw.circle(surface, self.color, (int(self.x), int(self.y)), r)


class PortalPair:
    """Clean glowing yellow-circle one-use portals that relocate randomly after use."""

    def __init__(self, candidate_spots: list[tuple[int, int]]) -> None:
        self.spots = candidate_spots
        self.a = pygame.Rect(0, 0, 32, 32)
        self.b = pygame.Rect(0, 0, 32, 32)
        self.recharge = 0.0
        self.relocate_random()

    @property
    def active(self) -> bool:
        return self.recharge <= 0.0

    def relocate_random(self) -> None:
        best_pair = random.sample(self.spots, 2)
        for _ in range(10):
            cand = random.sample(self.spots, 2)
            if math.hypot(cand[0][0] - cand[1][0], cand[0][1] - cand[1][1]) >= 340:
                best_pair = cand
                break
        self.a.center = best_pair[0]
        self.b.center = best_pair[1]

    def update(self, dt: float, particles: list[Particle]) -> None:
        if self.recharge > 0:
            self.recharge = max(0.0, self.recharge - dt)
            if self.recharge == 0.0:
                self.relocate_random()
                for p in (self.a, self.b):
                    for _ in range(8):
                        particles.append(Particle(p.centerx, p.centery, PORTAL_YELLOW))

    def try_warp(self, player: "Player", particles: list[Particle]) -> None:
        if not self.active:
            return
        origin = target = None
        if player.rect.colliderect(self.a):
            origin, target = self.a, self.b
        elif player.rect.colliderect(self.b):
            origin, target = self.b, self.a
        if origin and target:
            player.x = float(target.centerx - player.SIZE // 2)
            player.y = float(target.centery - player.SIZE // 2)
            player.rect.topleft = (round(player.x), round(player.y))
            player.vy = min(player.vy, -140.0)
            self.recharge = PORTAL_RECHARGE
            for p in (origin, target):
                for _ in range(12):
                    particles.append(Particle(p.centerx, p.centery, PORTAL_YELLOW))

    def draw(self, surface: pygame.Surface, elapsed: float) -> None:
        if not self.active:
            return
        pulse = int(1.5 * math.sin(elapsed * 6))
        for rect in (self.a, self.b):
            cx, cy = rect.center
            pygame.draw.circle(surface, GOLD_DARK, (cx, cy), 14 + pulse)
            pygame.draw.circle(surface, PORTAL_YELLOW, (cx, cy), 12 + pulse)
            pygame.draw.circle(surface, PORTAL_RING, (cx, cy), 6)


# ── Player (Sub-Stepped Swept Collision + Stressed Penguin) ────────────────────
class Player:
    SIZE = 34

    def __init__(self, idx: int, x: float, y: float, is_it: bool = False) -> None:
        self.idx = idx
        self.name = PLAYER_NAMES[idx]
        self.controls = PLAYER_CONTROLS[idx]
        self.rect = pygame.Rect(int(x), int(y), self.SIZE, self.SIZE)
        self.x = float(x)
        self.y = float(y)
        self.vx = 0.0
        self.vy = 0.0
        self.facing = 1
        self.is_it = is_it
        self.on_ground = False
        self.coyote = 0.0
        self.walk_phase = 0.0
        self.sweat_timer = random.uniform(0.3, 0.9)
        self.stress_level = 0.5

    def handle_input(self, keys: pygame.key.ScancodeWrapper) -> None:
        move = 0
        if keys[self.controls["left"]]:
            move -= 1
        if keys[self.controls["right"]]:
            move += 1

        max_spd = MOVE_SPEED * (1.06 if self.is_it else 1.0)
        self.vx = move * max_spd
        if move != 0:
            self.facing = move

        if keys[self.controls["jump"]] and self.coyote > 0:
            self.vy = JUMP_VEL
            self.on_ground = False
            self.coyote = 0.0

    def _hit_ceiling(self, new_top: int) -> None:
        self.rect.top = new_top
        self.y = float(self.rect.y)
        self.vy = max(MIN_HEAD_BOUNCE, abs(self.vy) * HEAD_BOUNCE_FACTOR)

    def _step_physics(
        self,
        sub_dt: float,
        platforms: list[pygame.Rect],
        ramps: list[Ramp],
        jump_pads: list[pygame.Rect],
        particles: list[Particle],
    ) -> None:
        prev_bottom = self.rect.bottom
        prev_top = self.rect.top
        self.vy = min(self.vy + GRAVITY * sub_dt, 1020.0)

        # Horizontal movement + corner-friendly side collision
        self.x += self.vx * sub_dt
        self.rect.x = round(self.x)
        if self.vx != 0:
            for plat in platforms:
                if self.rect.colliderect(plat):
                    overlap_y = min(self.rect.bottom, plat.bottom) - max(self.rect.top, plat.top)
                    if overlap_y > 6 and self.rect.bottom > plat.top + 6:
                        if self.vx > 0 and self.rect.right - plat.left <= 14:
                            self.rect.right = plat.left
                            self.x = float(self.rect.x)
                        elif self.vx < 0 and plat.right - self.rect.left <= 14:
                            self.rect.left = plat.right
                            self.x = float(self.rect.x)

        if self.rect.left < ARENA_L:
            self.rect.left = ARENA_L
            self.x = float(self.rect.x)
        elif self.rect.right > ARENA_R:
            self.rect.right = ARENA_R
            self.x = float(self.rect.x)

        # Vertical movement + swept top/underside collisions
        self.y += self.vy * sub_dt
        self.rect.y = round(self.y)
        self.on_ground = False

        if self.rect.top < 0:
            self._hit_ceiling(0)

        for plat in platforms:
            if not (self.rect.right > plat.left + 2 and self.rect.left < plat.right - 2):
                continue
            if self.vy >= 0 and prev_bottom <= plat.top + 5 and self.rect.bottom >= plat.top:
                self.rect.bottom = plat.top
                self.y = float(self.rect.y)
                self.vy = 0.0
                self.on_ground = True
            elif self.vy < 0 and prev_top >= plat.bottom - 5 and self.rect.top <= plat.bottom:
                self._hit_ceiling(plat.bottom)

        cx = self.rect.centerx
        for ramp in ramps:
            if ramp.x1 - 2 <= cx <= ramp.x2 + 2:
                sy = ramp.surface_y(cx)
                if not self.on_ground and self.vy >= -25 and prev_bottom <= sy + 12 and self.rect.bottom >= sy - 2:
                    self.rect.bottom = round(sy)
                    self.y = float(self.rect.y)
                    self.vy = 0.0
                    self.on_ground = True
                elif self.vy < 0 and prev_top >= sy + Ramp.THICKNESS - 4 and self.rect.top <= sy + Ramp.THICKNESS:
                    self._hit_ceiling(round(sy + Ramp.THICKNESS))

        if self.rect.bottom >= ARENA_B:
            self.rect.bottom = ARENA_B
            self.y = float(self.rect.y)
            self.vy = 0.0
            self.on_ground = True

        for pad in jump_pads:
            if self.rect.colliderect(pad):
                self.vy = JUMP_PAD_VEL
                self.on_ground = False
                self.coyote = 0.0
                for _ in range(8):
                    particles.append(Particle(pad.centerx, pad.top, (255, 224, 66)))

    def update(
        self,
        dt: float,
        platforms: list[pygame.Rect],
        ramps: list[Ramp],
        jump_pads: list[pygame.Rect],
        particles: list[Particle],
        tagger_pos: tuple[float, float] | None = None,
    ) -> None:
        for _ in range(2):
            self._step_physics(dt * 0.5, platforms, ramps, jump_pads, particles)

        self.coyote = COYOTE_TIME if self.on_ground else max(0.0, self.coyote - dt)
        self.walk_phase = self.walk_phase + dt * 15 if (abs(self.vx) > 10 or not self.on_ground) else 0.0

        if self.is_it:
            self.stress_level = 1.0
        elif tagger_pos is not None:
            dist = math.hypot(self.rect.centerx - tagger_pos[0], self.rect.centery - tagger_pos[1])
            self.stress_level = max(0.45, min(1.0, 1.15 - dist / 380.0))
        else:
            self.stress_level = 0.5

        self.sweat_timer -= dt * (0.8 + self.stress_level)
        if self.sweat_timer <= 0:
            self.sweat_timer = random.uniform(0.35, 0.85)
            side = -self.facing if random.random() < 0.7 else self.facing
            particles.append(
                Particle(
                    self.rect.centerx + side * 12,
                    self.rect.top + 2,
                    SWEAT_CYAN,
                    vx=side * random.uniform(45, 95),
                    vy=random.uniform(-140, -70),
                    radius=3,
                )
            )

    def draw(self, surface: pygame.Surface, elapsed: float, tag_cd: float) -> None:
        draw_penguin(
            surface,
            cx=self.rect.centerx,
            bottom=self.rect.bottom,
            idx=self.idx,
            facing=self.facing,
            is_it=self.is_it,
            stress=self.stress_level,
            walk_phase=self.walk_phase,
            elapsed=elapsed,
            scale=1.0,
            show_pointer=True,
            tag_cd=tag_cd,
        )


# ── Ice Land Decorations ───────────────────────────────────────────────────────
def draw_snowman(surface: pygame.Surface, x: int, bottom_y: int) -> None:
    pygame.draw.circle(surface, WHITE, (x, bottom_y - 12), 13)
    pygame.draw.circle(surface, WHITE, (x, bottom_y - 29), 9)
    pygame.draw.line(surface, (118, 74, 48), (x - 10, bottom_y - 16), (x - 21, bottom_y - 23), 2)
    pygame.draw.line(surface, (118, 74, 48), (x + 10, bottom_y - 16), (x + 21, bottom_y - 23), 2)
    pygame.draw.rect(surface, (234, 58, 52), (x - 9, bottom_y - 22, 18, 5), border_radius=2)
    pygame.draw.rect(surface, (234, 58, 52), (x + 2, bottom_y - 18, 5, 9), border_radius=2)
    pygame.draw.circle(surface, DARK, (x - 3, bottom_y - 31), 1)
    pygame.draw.circle(surface, DARK, (x + 3, bottom_y - 31), 1)
    pygame.draw.polygon(surface, (255, 148, 36), [(x, bottom_y - 29), (x + 7, bottom_y - 28), (x, bottom_y - 27)])
    pygame.draw.rect(surface, (76, 84, 98), (x - 10, bottom_y - 39, 20, 4), border_radius=1)
    pygame.draw.rect(surface, (76, 84, 98), (x - 7, bottom_y - 49, 14, 11), border_radius=2)


def draw_candy_cane(surface: pygame.Surface, x: int, bottom_y: int) -> None:
    pygame.draw.rect(surface, WHITE, (x - 5, bottom_y - 54, 10, 54), border_radius=4)
    pygame.draw.arc(surface, WHITE, (x - 23, bottom_y - 66, 28, 28), 0, math.pi, 9)
    for sy in range(bottom_y - 50, bottom_y - 4, 11):
        pygame.draw.line(surface, (242, 56, 56), (x - 5, sy), (x + 5, sy + 5), 4)
    pygame.draw.arc(surface, (242, 56, 56), (x - 23, bottom_y - 66, 28, 28), 0.7, 1.5, 7)
    pygame.draw.arc(surface, (242, 56, 56), (x - 23, bottom_y - 66, 28, 28), 2.1, 2.9, 7)


def draw_snowy_tree(surface: pygame.Surface, x: int, bottom_y: int, scale: float = 1.0) -> None:
    w_t = int(16 * scale)
    h_t = int(58 * scale)
    pygame.draw.rect(surface, ICE_TREE_TRUNK, (x - w_t // 2, bottom_y - h_t, w_t, h_t))
    top_w, top_h = int(52 * scale), int(42 * scale)
    pygame.draw.rect(surface, ICE_TREE_LEAF, (x - top_w // 2, bottom_y - h_t - top_h + 6, top_w, top_h), border_radius=11)
    side_w, side_h = int(30 * scale), int(22 * scale)
    pygame.draw.rect(surface, ICE_TREE_LEAF, (x - top_w // 2 - side_w // 2 + 4, bottom_y - int(h_t * 0.65), side_w, side_h), border_radius=8)
    pygame.draw.rect(surface, ICE_TREE_LEAF, (x + top_w // 2 - side_w // 2 - 4, bottom_y - int(h_t * 0.58), side_w, side_h), border_radius=8)


def draw_fairy_lights(
    surface: pygame.Surface,
    p1: tuple[int, int],
    p2: tuple[int, int],
    sag: int = 16,
    bulbs: int = 6,
) -> None:
    pts = []
    steps = max(12, bulbs * 3)
    for i in range(steps + 1):
        t = i / steps
        x = p1[0] + (p2[0] - p1[0]) * t
        y = p1[1] + (p2[1] - p1[1]) * t + math.sin(t * math.pi) * sag
        pts.append((x, y))
    pygame.draw.lines(surface, (78, 48, 36), False, pts, 2)

    bulb_colors = [(245, 64, 58), (255, 212, 46), (48, 214, 96), (54, 168, 255)]
    for i in range(1, bulbs + 1):
        idx = int(i * steps / (bulbs + 1))
        bx, by = pts[idx]
        pygame.draw.circle(surface, bulb_colors[i % len(bulb_colors)], (int(bx), int(by + 3)), 3)


# ── Map Builders (1280 x 720 HD — Clean 55-65px+ Gaps Everywhere) ──────────────
def build_ice_land() -> dict:
    center_plat = pygame.Rect(486, 360, 270, 12)
    platforms = [
        pygame.Rect(156, 178, 120, 12),    # upper-left
        pygame.Rect(330, 206, 220, 12),    # snowman ledge (ends at 550)
        pygame.Rect(90, 354, 174, 12),     # mid-left
        pygame.Rect(260, 434, 240, 12),    # lower-mid-left
        pygame.Rect(615, 250, 185, 12),    # upper-center (65px gap from snowman, 60px gap from right!)
        center_plat,                       # middle-center spawn platform
        pygame.Rect(475, 562, 215, 12),    # lower-center (128px above bottom floor)
        pygame.Rect(745, 504, 115, 12),    # step right of lower-center (55px gap)
        pygame.Rect(860, 222, 115, 12),    # upper-right mid (60px gap from upper-center)
        pygame.Rect(1030, 174, 125, 12),   # top-right (55px gap from upper-right mid)
        pygame.Rect(1145, 238, 95, 12),    # far-right upper
        pygame.Rect(1020, 314, 105, 12),   # mid-right upper
        pygame.Rect(940, 382, 220, 12),    # mid-right main tree ledge
        pygame.Rect(820, 444, 105, 12),    # candy cane ledge
        pygame.Rect(1080, 474, 160, 12),   # bottom-right jump-pad ledge (78px above lower ledge)
        pygame.Rect(1010, 564, 230, 12),   # bottom-right lower ledge
    ]
    ramps = [
        Ramp(40, 198, 112, 242),
        Ramp(318, 288, 456, 322),
        Ramp(760, 360, 822, 378),
        Ramp(84, 486, 180, 540),
        Ramp(202, 494, 298, 548),
        Ramp(322, 500, 420, 554),
    ]
    jump_pads = [
        pygame.Rect(46, ARENA_B - 16, 38, 16),
        pygame.Rect(1170, 458, 40, 16),
    ]
    portal_spots = [
        (216, 156), (400, 184), (174, 332), (420, 412),
        (705, 228), (802, 482), (918, 200), (1092, 152),
        (1066, 360), (1112, 542), (160, ARENA_B - 24), (582, 540),
    ]
    return {
        "theme": "ice",
        "platforms": platforms,
        "ramps": ramps,
        "jump_pads": jump_pads,
        "portals": PortalPair(portal_spots),
        "spawn_center": (center_plat.centerx, center_plat.top),
        "trees": [
            (130, 354, 0.9), (534, 360, 0.85), (760, 250, 0.95),
            (982, 382, 1.15), (532, 562, 0.9), (1040, 564, 0.8), (360, 434, 0.7),
        ],
        "snowmen": [(474, 206), (1116, ARENA_B)],
        "candy_canes": [(140, 516), (888, 444)],
        "fairy_strings": [
            ((186, 190), (184, 238), 7, 4), ((236, 190), (238, 236), 7, 4),
            ((330, 218), (326, 288), 9, 4), ((456, 328), (486, 360), 9, 3),
            ((500, 434), (632, 372), 11, 6), ((180, 540), (258, 542), 12, 5),
            ((298, 548), (328, 512), 7, 3), ((690, 562), (748, 516), 7, 3),
            ((975, 222), (1030, 186), 7, 3), ((1150, 250), (1120, 314), 9, 4),
            ((1112, 394), (1108, 436), 7, 4), ((1148, 394), (1144, 436), 7, 4),
        ],
    }


def build_jungle_map() -> dict:
    center_plat = pygame.Rect(518, 362, 280, 12)
    platforms = [
        pygame.Rect(40, 248, 104, 12),
        pygame.Rect(178, 306, 76, 12),
        pygame.Rect(60, 358, 78, 12),
        pygame.Rect(40, 424, 265, 12),
        pygame.Rect(106, 562, 140, 12),
        pygame.Rect(318, 358, 148, 12),
        pygame.Rect(310, 492, 164, 12),
        pygame.Rect(465, 242, 145, 12),
        pygame.Rect(665, 222, 150, 12),
        center_plat,
        pygame.Rect(468, 446, 355, 12),
        pygame.Rect(692, 498, 145, 12),
        pygame.Rect(870, 284, 190, 12),
        pygame.Rect(980, 218, 130, 12),
        pygame.Rect(938, 408, 200, 12),
        pygame.Rect(928, 490, 148, 12),
        pygame.Rect(850, 562, 340, 12),
        pygame.Rect(1158, 322, 72, 12),
    ]
    ramps = [
        Ramp(484, 496, 632, 578),
        Ramp(1112, 226, 1154, 252),
    ]
    jump_pads = [
        pygame.Rect(1194, ARENA_B - 16, 40, 16),
        pygame.Rect(194, 410, 38, 14),
    ]
    portal_spots = [
        (94, 226), (178, 402), (392, 336), (538, 220),
        (740, 200), (764, 476), (960, 262), (1045, 196),
        (1040, 386), (1004, 540), (160, ARENA_B - 24),
    ]
    return {
        "theme": "jungle",
        "platforms": platforms,
        "ramps": ramps,
        "jump_pads": jump_pads,
        "portals": PortalPair(portal_spots),
        "spawn_center": (center_plat.centerx, center_plat.top),
        "trees": [(120, 562, 1.0), (684, 222, 1.0), (748, 362, 0.75), (1054, 408, 0.85)],
        "snowmen": [],
        "candy_canes": [],
        "fairy_strings": [],
    }


def prerender_background(theme: str) -> pygame.Surface:
    surf = pygame.Surface((SCREEN_W, SCREEN_H))
    if theme == "ice":
        draw_gradient(surf, ICE_SKY_TOP, ICE_SKY_BOT)
        far_pts = [
            (0, SCREEN_H), (80, 360), (230, 300), (380, 380),
            (530, 325), (710, 395), (880, 290), (1060, 385),
            (1200, 315), (SCREEN_W, 375), (SCREEN_W, SCREEN_H),
        ]
        mid_pts = [
            (0, SCREEN_H), (140, 395), (300, 360), (470, 435),
            (665, 352), (835, 420), (1005, 365), (1165, 428),
            (SCREEN_W, 395), (SCREEN_W, SCREEN_H),
        ]
        pygame.draw.polygon(surf, ICE_MTN_LIGHT, far_pts)
        pygame.draw.polygon(surf, ICE_MTN_MID, mid_pts)
    else:
        draw_gradient(surf, JUNGLE_SKY_TOP, JUNGLE_SKY_BOT)
        for rx, rw, rh in [(70, 140, 265), (320, 160, 240), (480, 115, 300), (900, 150, 255), (1075, 115, 290)]:
            pygame.draw.rect(surf, (94, 168, 252), (rx, SCREEN_H - rh, rw, rh), border_radius=10)
    return surf


def draw_arena_frame(surface: pygame.Surface, theme: str) -> None:
    border_c = ICE_BORDER if theme == "ice" else JUNGLE_BORDER
    pygame.draw.rect(surface, border_c, (0, 0, ARENA_L, SCREEN_H))
    pygame.draw.rect(surface, border_c, (ARENA_R, 0, SCREEN_W - ARENA_R, SCREEN_H))
    pygame.draw.rect(surface, border_c, (0, ARENA_B, SCREEN_W, SCREEN_H - ARENA_B))

    if theme == "ice":
        pygame.draw.line(surface, ICE_PLAT_TOP, (ARENA_L, 0), (ARENA_L, ARENA_B), 3)
        pygame.draw.line(surface, ICE_PLAT_TOP, (ARENA_R, 0), (ARENA_R, ARENA_B), 3)
        pygame.draw.line(surface, ICE_PLAT_TOP, (ARENA_L, ARENA_B), (ARENA_R, ARENA_B), 4)
        for x in range(ARENA_L + 8, ARENA_R, 20):
            pygame.draw.line(surface, ICE_PLAT_LINE, (x, ARENA_B + 3), (x + 9, ARENA_B + 3), 2)
    else:
        pygame.draw.line(surface, JUNGLE_PLAT_TOP, (ARENA_L, ARENA_B), (ARENA_R, ARENA_B), 5)


def draw_platform(surface: pygame.Surface, plat: pygame.Rect, theme: str) -> None:
    if theme == "ice":
        pygame.draw.rect(surface, ICE_PLAT_BODY, plat, border_radius=3)
        pygame.draw.rect(surface, ICE_PLAT_TOP, (plat.x, plat.y, plat.w, 4), border_radius=2)
        pygame.draw.line(surface, ICE_PLAT_LINE, (plat.x, plat.bottom), (plat.right, plat.bottom), 2)
        for dx in range(plat.x + 7, plat.right - 7, 16):
            pygame.draw.line(surface, ICE_PLAT_LINE, (dx, plat.y + 7), (dx + 6, plat.y + 7), 2)
    else:
        pygame.draw.rect(surface, JUNGLE_PLAT_BODY, plat, border_radius=3)
        pygame.draw.rect(surface, JUNGLE_PLAT_TOP, (plat.x, plat.y, plat.w, 4), border_radius=2)


def draw_stress_vignette(surface: pygame.Surface, intensity: float) -> None:
    if intensity <= 0.02:
        return
    alpha = int(min(115, intensity * 115))
    vig = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
    pygame.draw.rect(vig, (235, 36, 48, alpha), (ARENA_L, 0, ARENA_R - ARENA_L, ARENA_B), width=14)
    surface.blit(vig, (0, 0))


# ── Main Game App ──────────────────────────────────────────────────────────────
def main() -> None:
    pygame.init()
    screen = pygame.display.set_mode((SCREEN_W, SCREEN_H), pygame.SCALED)
    pygame.display.set_caption("TAG — Waddle Penguins (HD)")
    clock = pygame.time.Clock()

    font_title = pygame.font.SysFont("arial", 112, bold=True)
    font_head = pygame.font.SysFont("arial", 60, bold=True)
    font_timer = pygame.font.SysFont("arial", 58, bold=True)
    font_btn = pygame.font.SysFont("arial", 32, bold=True)
    font_tag = pygame.font.SysFont("arial", 22, bold=True)
    font_sm = pygame.font.SysFont("arial", 16, bold=True)

    state = "MENU"
    num_players = 2
    time_options = [60, 120, 180]
    time_idx = 1
    selected_map = "ice"

    menu_bg = prerender_background("ice")
    game_bg = prerender_background("ice")
    map_data = build_ice_land()
    players: list[Player] = []
    particles: list[Particle] = []
    snowflakes = [(random.uniform(ARENA_L, ARENA_R), random.uniform(0, ARENA_B), random.uniform(24, 58)) for _ in range(55)]

    time_left = float(time_options[time_idx])
    tag_cd = 1.2
    elapsed = 0.0
    paused = False
    game_over = False
    loser_name = ""

    def start_match(map_name: str) -> None:
        nonlocal map_data, game_bg, players, particles, time_left, tag_cd, paused, game_over, loser_name, selected_map
        selected_map = map_name
        map_data = build_ice_land() if map_name == "ice" else build_jungle_map()
        game_bg = prerender_background(map_data["theme"])

        it_idx = random.randint(0, num_players - 1)
        spawn_cx, spawn_y = map_data["spawn_center"]
        spacing = 54
        start_x = spawn_cx - ((num_players - 1) * spacing) // 2 - Player.SIZE // 2
        players = [
            Player(i, start_x + i * spacing, spawn_y - Player.SIZE, is_it=(i == it_idx))
            for i in range(num_players)
        ]

        particles = []
        time_left = float(time_options[time_idx])
        tag_cd = 1.2
        paused = False
        game_over = False
        loser_name = ""

    btn_2p = pygame.Rect(SCREEN_W // 2 - 140, 316, 280, 62)
    btn_3p = pygame.Rect(SCREEN_W // 2 - 140, 404, 280, 62)
    btn_4p = pygame.Rect(SCREEN_W // 2 - 140, 492, 280, 62)

    card_jungle = pygame.Rect(SCREEN_W // 2 - 390, 245, 345, 245)
    card_ice = pygame.Rect(SCREEN_W // 2 + 45, 245, 345, 245)
    btn_time = pygame.Rect(SCREEN_W // 2 - 155, 565, 310, 64)
    btn_back = pygame.Rect(34, SCREEN_H - 92, 64, 64)
    btn_pause = pygame.Rect(SCREEN_W // 2 - 24, ARENA_B - 38, 48, 38)

    while True:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)
        elapsed += dt
        mouse_pos = pygame.mouse.get_pos()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    if state == "PLAYING":
                        state = "MAP_SELECT"
                    elif state == "MAP_SELECT":
                        state = "MENU"
                    else:
                        pygame.quit()
                        sys.exit()
                elif state == "PLAYING":
                    if event.key == pygame.K_p and not game_over:
                        paused = not paused
                    elif event.key == pygame.K_r:
                        start_match(selected_map)
                    elif event.key == pygame.K_m and game_over:
                        state = "MENU"

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                mx, my = event.pos
                if state == "MENU":
                    if btn_2p.collidepoint(mx, my):
                        num_players = 2
                        state = "MAP_SELECT"
                    elif btn_3p.collidepoint(mx, my):
                        num_players = 3
                        state = "MAP_SELECT"
                    elif btn_4p.collidepoint(mx, my):
                        num_players = 4
                        state = "MAP_SELECT"
                elif state == "MAP_SELECT":
                    if card_ice.collidepoint(mx, my):
                        start_match("ice")
                        state = "PLAYING"
                    elif card_jungle.collidepoint(mx, my):
                        start_match("jungle")
                        state = "PLAYING"
                    elif btn_time.collidepoint(mx, my):
                        time_idx = (time_idx + 1) % len(time_options)
                    elif btn_back.collidepoint(mx, my):
                        state = "MENU"
                elif state == "PLAYING":
                    if btn_pause.collidepoint(mx, my) and not game_over:
                        paused = not paused

        # ── MENU SCREEN (4 Towers + Hanging Portrait Flags) ────────────────────
        if state == "MENU":
            screen.blit(menu_bg, (0, 0))

            for i, (sx, sy, spd) in enumerate(snowflakes):
                nx = (sx + math.sin(elapsed * 1.4 + i) * 14 * dt) % SCREEN_W
                ny = (sy + spd * 0.65 * dt) % SCREEN_H
                snowflakes[i] = (nx, ny, spd)
                pygame.draw.circle(screen, WHITE, (int(nx), int(ny)), 2)

            tower_specs = [
                (118, 465, 0, 1),
                (298, 535, 1, 1),
                (982, 535, 2, -1),
                (1162, 465, 3, -1),
            ]
            for cx, ty, idx, facing in tower_specs:
                draw_home_tower_and_flag(screen, cx, ty, idx, facing, elapsed, font_tag)

            pygame.draw.rect(screen, ICE_PLAT_TOP, (0, SCREEN_H - 14, SCREEN_W, 14))
            draw_outlined_text(screen, "TAG", font_title, WHITE, DARK, (SCREEN_W // 2, 132), 6)

            panel = pygame.Rect(SCREEN_W // 2 - 196, 260, 392, 446)
            pygame.draw.rect(screen, MENU_PANEL_DARK, panel.move(0, 8), border_radius=28)
            pygame.draw.rect(screen, MENU_PANEL, panel, border_radius=28)
            pygame.draw.rect(screen, WHITE, panel, width=3, border_radius=28)

            for rect, label, col in [
                (btn_2p, "2 PLAYERS", BTN_RED),
                (btn_3p, "3 PLAYERS", BTN_YELLOW),
                (btn_4p, "4 PLAYERS", BTN_GREEN),
            ]:
                hovered = rect.collidepoint(mouse_pos)
                draw_r = rect.inflate(8, 4) if hovered else rect
                pygame.draw.rect(screen, DARK, draw_r.move(0, 4), border_radius=12)
                pygame.draw.rect(screen, col, draw_r, border_radius=12)
                pygame.draw.rect(screen, WHITE, draw_r, width=2, border_radius=12)
                draw_outlined_text(screen, label, font_btn, WHITE, (78, 38, 120), draw_r.center, 2)

            ctrl_lines = ["P1 Blue: W A D   |   P2 Red: Arrows", "P3 Yellow: I J L   |   P4 Green: T F H"]
            for i, line in enumerate(ctrl_lines):
                lbl = font_sm.render(line, True, WHITE)
                screen.blit(lbl, (SCREEN_W // 2 - lbl.get_width() // 2, 588 + i * 24))

            pygame.display.flip()
            continue

        # ── MAP SELECT SCREEN ──────────────────────────────────────────────────
        if state == "MAP_SELECT":
            screen.fill(MAP_BG)
            draw_outlined_text(screen, "CHOOSE MAP", font_head, WHITE, (32, 92, 122), (SCREEN_W // 2, 112), 4)

            for card, is_ice in [(card_jungle, False), (card_ice, True)]:
                hovered = card.collidepoint(mouse_pos)
                c_rect = card.inflate(10, 8) if hovered else card
                if not is_ice:
                    pygame.draw.rect(screen, (64, 178, 224), c_rect, border_radius=20)
                    pygame.draw.rect(screen, JUNGLE_BORDER, (c_rect.x, c_rect.bottom - 84, c_rect.w, 84), border_radius=20)
                    pygame.draw.rect(screen, JUNGLE_PLAT_TOP, (c_rect.x, c_rect.bottom - 92, c_rect.w, 16))
                    pygame.draw.rect(screen, JUNGLE_TRUNK, (c_rect.x + 92, c_rect.bottom - 162, 18, 72))
                    pygame.draw.rect(screen, JUNGLE_LEAF, (c_rect.x + 68, c_rect.bottom - 198, 66, 46), border_radius=12)
                    pygame.draw.rect(screen, JUNGLE_TRUNK, (c_rect.right - 110, c_rect.bottom - 138, 16, 48))
                    pygame.draw.rect(screen, JUNGLE_LEAF, (c_rect.right - 130, c_rect.bottom - 168, 56, 38), border_radius=12)
                    pygame.draw.rect(screen, WHITE, c_rect, width=4, border_radius=20)
                    draw_outlined_text(screen, "JUNGLE", font_btn, WHITE, DARK, (c_rect.centerx, c_rect.bottom - 42), 2)
                else:
                    pygame.draw.rect(screen, ICE_SKY_TOP, c_rect, border_radius=20)
                    pygame.draw.rect(screen, ICE_BORDER, (c_rect.x, c_rect.bottom - 84, c_rect.w, 84), border_radius=20)
                    pygame.draw.rect(screen, WHITE, (c_rect.x, c_rect.bottom - 92, c_rect.w, 14))
                    draw_snowman(screen, c_rect.x + 78, c_rect.bottom - 90)
                    draw_candy_cane(screen, c_rect.centerx, c_rect.bottom - 90)
                    draw_snowy_tree(screen, c_rect.right - 74, c_rect.bottom - 90, 0.9)
                    pygame.draw.rect(screen, WHITE, c_rect, width=4, border_radius=20)
                    draw_outlined_text(screen, "ICE LAND", font_btn, WHITE, DARK, (c_rect.centerx, c_rect.bottom - 42), 2)

            pygame.draw.rect(screen, MAP_BG, btn_time, border_radius=10)
            pygame.draw.rect(screen, WHITE, btn_time, width=4, border_radius=10)
            draw_outlined_text(screen, f"TIME: {time_options[time_idx]}s", font_btn, WHITE, (32, 92, 122), btn_time.center, 2)

            pygame.draw.rect(screen, WHITE, btn_back, width=4, border_radius=8)
            draw_outlined_text(screen, "<", font_btn, WHITE, DARK, btn_back.center, 2)

            pygame.display.flip()
            continue

        # ── PLAYING UPDATE ─────────────────────────────────────────────────────
        min_chase_dist = 9999.0
        if not paused and not game_over:
            keys = pygame.key.get_pressed()
            map_data["portals"].update(dt, particles)

            tagger = next((p for p in players if p.is_it), None)
            tagger_pos = tagger.rect.center if tagger else None

            for p in players:
                p.handle_input(keys)
                p.update(dt, map_data["platforms"], map_data["ramps"], map_data["jump_pads"], particles, tagger_pos)
                map_data["portals"].try_warp(p, particles)

            tag_cd = max(0.0, tag_cd - dt)
            if tagger:
                for other in players:
                    if other is not tagger:
                        d = math.hypot(tagger.rect.centerx - other.rect.centerx, tagger.rect.centery - other.rect.centery)
                        min_chase_dist = min(min_chase_dist, d)
                        if tag_cd <= 0 and tagger.rect.colliderect(other.rect):
                            tagger.is_it = False
                            other.is_it = True
                            tag_cd = TAG_COOLDOWN
                            mx = (tagger.rect.centerx + other.rect.centerx) / 2
                            my = (tagger.rect.centery + other.rect.centery) / 2
                            for _ in range(16):
                                particles.append(Particle(mx, my, WHITE))
                            break

            time_left = max(0.0, time_left - dt)
            if time_left <= 0:
                game_over = True
                loser = next((p for p in players if p.is_it), players[0])
                loser_name = loser.name

        for pt in particles:
            pt.update(dt)
        particles = [pt for pt in particles if pt.life > 0]

        if map_data["theme"] == "ice":
            snowflakes = [
                (
                    (sx + math.sin(elapsed * 1.8 + i) * 16 * dt - ARENA_L) % (ARENA_R - ARENA_L) + ARENA_L,
                    (sy + spd * dt) % ARENA_B,
                    spd,
                )
                for i, (sx, sy, spd) in enumerate(snowflakes)
            ]

        # ── PLAYING DRAW ───────────────────────────────────────────────────────
        screen.blit(game_bg, (0, 0))
        theme = map_data["theme"]

        if theme == "ice":
            for sx, sy, _ in snowflakes:
                pygame.draw.circle(screen, WHITE, (int(sx), int(sy)), 2)

        for tx, ty, sc in map_data["trees"]:
            if theme == "ice":
                draw_snowy_tree(screen, tx, ty, sc)
            else:
                pygame.draw.rect(screen, JUNGLE_TRUNK, (tx - 7, ty - int(54 * sc), 14, int(54 * sc)))
                pygame.draw.rect(screen, JUNGLE_LEAF, (tx - 23, ty - int(86 * sc), 46, 36), border_radius=10)

        for sx, sy in map_data["snowmen"]:
            draw_snowman(screen, sx, sy)
        for cx, cy in map_data["candy_canes"]:
            draw_candy_cane(screen, cx, cy)
        for p1, p2, sag, bulbs in map_data["fairy_strings"]:
            draw_fairy_lights(screen, p1, p2, sag, bulbs)

        for plat in map_data["platforms"]:
            draw_platform(screen, plat, theme)
        for ramp in map_data["ramps"]:
            ramp.draw(screen, theme)

        for pad in map_data["jump_pads"]:
            pad_col = (255, 224, 62) if theme == "ice" else (255, 94, 198)
            pygame.draw.rect(screen, pad_col, pad, border_top_left_radius=14, border_top_right_radius=14)
            inner = pad.inflate(-12, -5)
            pygame.draw.rect(screen, WHITE, inner, border_top_left_radius=9, border_top_right_radius=9)

        map_data["portals"].draw(screen, elapsed)
        for p in players:
            p.draw(screen, elapsed, tag_cd)
        for pt in particles:
            pt.draw(screen)

        time_tension = max(0.0, (15.0 - time_left) / 15.0)
        chase_tension = max(0.0, (160.0 - min_chase_dist) / 160.0) * 0.65
        pulse = 0.55 + 0.45 * math.sin(elapsed * (10 if time_left <= 10 else 6))
        draw_stress_vignette(screen, max(time_tension, chase_tension) * pulse)

        draw_arena_frame(screen, theme)

        timer_str = str(math.ceil(time_left))
        t_col = (255, 96, 96) if time_left <= 15 else WHITE
        draw_outlined_text(screen, timer_str, font_timer, t_col, (76, 86, 134), (SCREEN_W // 2, 48), 3)

        pause_surf = pygame.Surface((36, 36), pygame.SRCALPHA)
        pygame.draw.rect(pause_surf, (255, 255, 255, 160), (4, 4, 10, 28), border_radius=4)
        pygame.draw.rect(pause_surf, (255, 255, 255, 160), (22, 4, 10, 28), border_radius=4)
        screen.blit(pause_surf, (SCREEN_W // 2 - 18, ARENA_B - 34))

        if paused or game_over:
            ov = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
            ov.fill((20, 28, 56, 165))
            screen.blit(ov, (0, 0))
            if paused:
                draw_outlined_text(screen, "PAUSED", font_head, WHITE, DARK, (SCREEN_W // 2, SCREEN_H // 2 - 24), 4)
                draw_outlined_text(screen, "Press P to resume  |  ESC for maps", font_tag, WHITE, DARK, (SCREEN_W // 2, SCREEN_H // 2 + 38), 2)
            else:
                draw_outlined_text(screen, f"{loser_name} was IT!", font_head, WHITE, DARK, (SCREEN_W // 2, SCREEN_H // 2 - 34), 4)
                draw_outlined_text(screen, "Press R for Rematch  |  M for Menu", font_tag, WHITE, DARK, (SCREEN_W // 2, SCREEN_H // 2 + 34), 2)

        pygame.display.flip()


if __name__ == "__main__":
    main()