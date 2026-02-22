#!/usr/bin/env python3
"""
Pong Brick Blast — 2-player Pong with destructible bricks and power-ups.

Controls:
  Left  player : W / S to move,  Q      to use item
  Right player : ↑ / ↓ to move,  ENTER  to use item
  P  : pause / unpause
  R  : restart  (on game-over screen)
  ESC: quit
"""

import math
import random
import sys

import pygame
import yaml

# ── Load configuration ────────────────────────────────────────────────────────
with open("config.yaml") as f:
    _cfg = yaml.safe_load(f)

WIN_SCORE    = int(_cfg["game"]["win_score"])
FPS          = int(_cfg["game"]["fps"])

INIT_SPEED   = float(_cfg["ball"]["initial_speed"])
SPEED_FACTOR = float(_cfg["ball"]["speed_increase_factor"])
MAX_ANGLE    = math.radians(float(_cfg["ball"]["max_reflection_angle_deg"]))

BRICK_COUNT  = int(_cfg["bricks"]["count"])

ITEM_INTERVAL = float(_cfg["items"]["spawn_interval_sec"])
EFFECT_DUR    = float(_cfg["items"]["paddle_effect_duration_sec"])

PAD_BASE_H  = int(_cfg["paddle"]["base_height"])
PAD_EXT_H   = int(_cfg["paddle"]["extended_height"])
PAD_SHORT_H = int(_cfg["paddle"]["shortened_height"])
PAD_SPEED   = int(_cfg["paddle"]["speed"])

# Ball max speed derived from paddle speed so the two stay in sync
MAX_SPEED   = PAD_SPEED * float(_cfg["ball"]["max_speed_pct_of_paddle"]) / 100.0

# ── Screen / layout constants ─────────────────────────────────────────────────
W, H         = 800, 600
PAD_W        = 14
PAD_MARGIN   = 30       # px from screen edge to paddle face
BALL_R       = 8
BRICK_W      = 40
BRICK_H      = 20
ITEM_SZ      = 32
MISSILE_W    = 22
MISSILE_H    = 8
MISSILE_SPD  = 9
MISSILE_MAX  = 5

# ── Colour palette ────────────────────────────────────────────────────────────
C_BG      = ( 15,  15,  30)
C_MID     = ( 40,  40,  60)
C_PAD     = (210, 210, 210)
C_BALL    = (255, 230,  70)
C_BALL_HL = (255, 255, 200)
C_BRICK   = ( 70, 150, 255)
C_BRKBRD  = ( 30,  80, 180)
C_ITEM    = (255, 200,  30)
C_ITEMTXT = ( 20,  20,  20)
C_MSL_L   = (255,  90,  50)
C_MSL_R   = ( 50, 200, 255)
C_HUD     = (170, 170, 170)
C_WIN     = (255, 230,  70)
C_HINT    = ( 55,  55,  75)

ITEM_TYPES = ["missile", "long_paddle", "short_paddle"]


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


# ─────────────────────────────────────────────────────────────────────────────
class Paddle:
    """Vertically-moving paddle that can hold one power-up item."""

    def __init__(self, x: int, is_left: bool):
        self.is_left    = is_left
        self.w          = PAD_W
        self.h          = PAD_BASE_H
        self.x          = x
        self.y          = float(H // 2 - PAD_BASE_H // 2)
        self.eff_timer  = 0.0   # seconds remaining on size effect
        self.item       = None  # "missile" | "long_paddle" | "short_paddle" | None
        self.ammo       = 0     # missiles remaining
        self.speed      = PAD_SPEED          # current effective speed (can be reduced by missiles)
        self.slow_stacks = 0                 # number of missile hits still active
        self.slow_timer  = 0.0              # seconds until speed restores
        self._sync()

    def _sync(self):
        self.rect = pygame.Rect(self.x, int(self.y), self.w, self.h)

    def move(self, dy: int):
        self.y = clamp(self.y + dy, 0, H - self.h)
        self._sync()

    def set_height(self, new_h: int):
        """Resize keeping vertical centre on screen."""
        cy     = self.y + self.h / 2
        self.h = new_h
        self.y = clamp(cy - new_h / 2, 0, H - new_h)
        self._sync()

    def pick_item(self, item_type: str):
        self.item = item_type
        if item_type == "missile":
            self.ammo = MISSILE_MAX

    def apply_missile_hit(self):
        """
        Each missile hit slows this paddle by 10 % of base speed.
        Stacks are capped so speed never drops below 10 % of base.
        The debuff timer resets with every new hit.
        """
        self.slow_stacks = min(self.slow_stacks + 1, 9)   # cap: 9×10 % = 90 % max slow
        self.slow_timer  = EFFECT_DUR
        self.speed       = PAD_SPEED * max(1.0 - 0.1 * self.slow_stacks, 0.1)

    def update(self, dt: float):
        # Count down size effect; restore base height when it expires.
        if self.eff_timer > 0:
            self.eff_timer -= dt
            if self.eff_timer <= 0:
                self.set_height(PAD_BASE_H)

        # Count down missile-slow effect; restore full speed when it expires.
        if self.slow_timer > 0:
            self.slow_timer -= dt
            if self.slow_timer <= 0:
                self.slow_stacks = 0
                self.speed       = PAD_SPEED

    def draw(self, surf):
        # Tint the paddle red when slowed by a missile hit
        color = C_PAD if self.slow_stacks == 0 else (
            int(210 + 45 * min(self.slow_stacks / 9, 1)),   # R stays high → orange-red
            int(210 * max(1 - self.slow_stacks / 9, 0)),    # G fades out
            int(210 * max(1 - self.slow_stacks / 9, 0)),    # B fades out
        )
        pygame.draw.rect(surf, color, self.rect, border_radius=5)


# ─────────────────────────────────────────────────────────────────────────────
class Ball:
    """Ball with position, velocity, Pong-style angle control, and acceleration."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.x     = float(W // 2)
        self.y     = float(H // 2)
        self.speed = INIT_SPEED
        # Random initial angle — avoid near-vertical trajectories
        a  = random.uniform(-MAX_ANGLE * 0.5, MAX_ANGLE * 0.5)
        sx = random.choice([-1, 1])
        self.vx = math.cos(a) * self.speed * sx
        self.vy = math.sin(a) * self.speed

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x) - BALL_R, int(self.y) - BALL_R,
                           BALL_R * 2, BALL_R * 2)

    # ── Internal physics helpers ───────────────────────────────────────────────

    def _accel(self):
        """Increase speed by SPEED_FACTOR, capped at MAX_SPEED."""
        self.speed = min(self.speed * SPEED_FACTOR, MAX_SPEED)

    def _cap_vy(self):
        """
        Clamp |vy| to 90 % of paddle speed so the ball is always catchable
        by a player moving at full speed.  Speed magnitude is preserved by
        compensating vx.
        """
        max_vy = PAD_SPEED * 0.9
        if abs(self.vy) > max_vy:
            sign_vy = 1.0 if self.vy > 0 else -1.0
            self.vy = sign_vy * max_vy
            sign_vx = 1.0 if self.vx >= 0 else -1.0
            self.vx = sign_vx * math.sqrt(max(0.0, self.speed ** 2 - self.vy ** 2))

    def _scale_to_speed(self):
        """Rescale (vx, vy) so their magnitude equals self.speed."""
        mag = math.hypot(self.vx, self.vy)
        if mag:
            r = self.speed / mag
            self.vx *= r
            self.vy *= r

    def _reflect_wall(self):
        """
        Top/bottom wall hit: reflect vy, accelerate, re-scale velocity.
        Preserves the ball's horizontal direction.
        """
        self.vy = -self.vy
        self._accel()
        self._scale_to_speed()
        self._cap_vy()

    def _apply_angle(self, collider: pygame.Rect, new_dir_x: int):
        """
        Pong-style angle control used on paddle hits and brick side hits.

        offset = clamp( (ball_y - collider_centre_y) / (collider_height/2), -1, 1 )
        angle  = offset × MAX_ANGLE
        New velocity: vx = cos(angle)*speed*new_dir_x, vy = sin(angle)*speed
        Speed is first multiplied by SPEED_FACTOR.
        """
        offset  = (self.y - collider.centery) / (collider.height / 2)
        offset  = clamp(offset, -1.0, 1.0)
        angle   = offset * MAX_ANGLE
        self._accel()
        self.vx = math.cos(angle) * self.speed * new_dir_x
        self.vy = math.sin(angle) * self.speed
        self._cap_vy()

    def _reflect_vert_brick(self):
        """
        Top/bottom face of a brick: reflect vy, accelerate, preserve direction.
        """
        self.vy = -self.vy
        self._accel()
        self._scale_to_speed()
        self._cap_vy()

    # ── Main update ────────────────────────────────────────────────────────────

    def move_and_collide(self, paddles: list, bricks: list):
        """
        Move ball with sub-steps to prevent tunnelling through thin objects.
        Returns: "right_score" | "left_score" | None
        """
        # Number of sub-steps scales with speed to prevent tunnelling
        steps = max(1, int(self.speed / BALL_R) + 1)
        sdx   = self.vx / steps
        sdy   = self.vy / steps

        for _ in range(steps):
            self.x += sdx
            self.y += sdy

            # ── Wall (top / bottom) ────────────────────────────────────────
            if self.y - BALL_R < 0:
                self.y = float(BALL_R)
                self._reflect_wall()
                sdx, sdy = self.vx / steps, self.vy / steps

            elif self.y + BALL_R > H:
                self.y = float(H - BALL_R)
                self._reflect_wall()
                sdx, sdy = self.vx / steps, self.vy / steps

            # ── Paddle ────────────────────────────────────────────────────
            for pad in paddles:
                if self.rect.colliderect(pad.rect):
                    if pad.is_left:
                        self.x = float(pad.rect.right + BALL_R)
                        self._apply_angle(pad.rect, 1)   # send ball rightward
                    else:
                        self.x = float(pad.rect.left - BALL_R)
                        self._apply_angle(pad.rect, -1)  # send ball leftward
                    sdx, sdy = self.vx / steps, self.vy / steps

            # ── Bricks ────────────────────────────────────────────────────
            for brick in list(bricks):
                if not self.rect.colliderect(brick.rect):
                    continue
                bricks.remove(brick)

                # Determine collision face by comparing overlap depths
                br    = brick.rect
                bl    = self.rect
                ovl_x = min(bl.right, br.right)   - max(bl.left, br.left)
                ovl_y = min(bl.bottom, br.bottom)  - max(bl.top, br.top)

                if ovl_x <= ovl_y:
                    # Side (left/right) hit — use Pong-style angle control
                    new_dir = 1 if self.vx < 0 else -1
                    self._apply_angle(brick.rect, new_dir)
                else:
                    # Top/bottom hit — reflect vy
                    self._reflect_vert_brick()

                sdx, sdy = self.vx / steps, self.vy / steps
                break  # one brick resolved per sub-step

            # ── Scoring ───────────────────────────────────────────────────
            if self.x < 0:
                return "right_score"   # ball left the left boundary
            if self.x > W:
                return "left_score"    # ball left the right boundary

        return None

    def draw(self, surf):
        pygame.draw.circle(surf, C_BALL,    (int(self.x), int(self.y)), BALL_R)
        pygame.draw.circle(surf, C_BALL_HL, (int(self.x) - 2, int(self.y) - 2),
                           BALL_R // 3)


# ─────────────────────────────────────────────────────────────────────────────
class Brick:
    """Destructible obstacle in the central play area."""

    def __init__(self, x: int, y: int):
        self.rect = pygame.Rect(x, y, BRICK_W, BRICK_H)

    def draw(self, surf):
        pygame.draw.rect(surf, C_BRICK,  self.rect, border_radius=3)
        pygame.draw.rect(surf, C_BRKBRD, self.rect, 2, border_radius=3)


# ─────────────────────────────────────────────────────────────────────────────
class ItemBox:
    """Randomly spawned ? box; touching it gives a random power-up."""

    def __init__(self, side: str):
        # Spawn adjacent to the given paddle side.
        # The box half-overlaps the paddle's x-range so the player must
        # move vertically to the correct position to pick it up.
        if side == 'left':
            x = PAD_MARGIN + PAD_W - ITEM_SZ // 2   # partially behind left paddle
        else:
            x = W - PAD_MARGIN - PAD_W - ITEM_SZ // 2  # partially behind right paddle
        y = random.randint(ITEM_SZ, H - ITEM_SZ * 2)
        self.rect      = pygame.Rect(x, y, ITEM_SZ, ITEM_SZ)
        self.item_type = random.choice(ITEM_TYPES)

    def draw(self, surf, font):
        pygame.draw.rect(surf, C_ITEM,       self.rect, border_radius=6)
        pygame.draw.rect(surf, (200, 150, 0), self.rect, 2, border_radius=6)
        lbl = font.render("?", True, C_ITEMTXT)
        surf.blit(lbl, lbl.get_rect(center=self.rect.center))


# ─────────────────────────────────────────────────────────────────────────────
class Missile:
    """Horizontally-flying projectile (missile item). Destroys bricks on hit."""

    def __init__(self, x: int, y: int, direction: int, color):
        self.rect      = pygame.Rect(x, y - MISSILE_H // 2, MISSILE_W, MISSILE_H)
        self.direction = direction  # +1 = rightward, -1 = leftward
        self.color     = color

    def update(self):
        self.rect.x += MISSILE_SPD * self.direction

    @property
    def off_screen(self) -> bool:
        return self.rect.right < 0 or self.rect.left > W

    def draw(self, surf):
        pygame.draw.rect(surf, self.color, self.rect, border_radius=3)
        # Draw arrowhead tip in the direction of travel
        tip_x = self.rect.right if self.direction == 1 else self.rect.left
        pts = [
            (tip_x,                           self.rect.centery),
            (tip_x - self.direction * 10,     self.rect.top),
            (tip_x - self.direction * 10,     self.rect.bottom),
        ]
        pygame.draw.polygon(surf, self.color, pts)


# ─────────────────────────────────────────────────────────────────────────────
class Game:
    """Top-level controller: input → logic → render."""

    def __init__(self):
        pygame.init()
        self.screen   = pygame.display.set_mode((W, H))
        pygame.display.set_caption("Pong Brick Blast")
        self.clock    = pygame.time.Clock()
        self.font_lg  = pygame.font.SysFont("monospace", 48, bold=True)
        self.font_md  = pygame.font.SysFont("monospace", 28, bold=True)
        self.font_sm  = pygame.font.SysFont("monospace", 16)
        self._new_game()

    # ── Setup ─────────────────────────────────────────────────────────────────

    def _new_game(self):
        """Full reset including scores."""
        self.scores    = [0, 0]
        self.paused    = False
        self.game_over = False
        self.winner    = None
        self._reset_round()

    def _reset_round(self):
        """Reset everything except scores (called after each point)."""
        self.paddle_l  = Paddle(PAD_MARGIN, is_left=True)
        self.paddle_r  = Paddle(W - PAD_MARGIN - PAD_W, is_left=False)
        self.ball      = Ball()
        self.bricks    = self._spawn_bricks()
        self.missiles   = []
        self.item_boxes = []          # up to two boxes active at a time (one per side)
        self.item_timer = ITEM_INTERVAL

    def _spawn_bricks(self) -> list:
        """
        Place BRICK_COUNT bricks in the central area, no overlapping,
        no contact with either paddle column.
        """
        bricks  = []
        ax1, ax2 = W // 2 - 150, W // 2 + 150
        ay1, ay2 = 40, H - 40
        pad_l_r  = pygame.Rect(PAD_MARGIN, 0, PAD_W, H)
        pad_r_r  = pygame.Rect(W - PAD_MARGIN - PAD_W, 0, PAD_W, H)

        for _ in range(3000):
            if len(bricks) >= BRICK_COUNT:
                break
            x    = random.randint(ax1, ax2 - BRICK_W)
            y    = random.randint(ay1, ay2 - BRICK_H)
            cand = pygame.Rect(x, y, BRICK_W, BRICK_H)
            # Require a 6-px gap between bricks
            if any(cand.inflate(6, 6).colliderect(b.rect) for b in bricks):
                continue
            if cand.colliderect(pad_l_r) or cand.colliderect(pad_r_r):
                continue
            bricks.append(Brick(x, y))
        return bricks

    # ── Input ─────────────────────────────────────────────────────────────────

    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self._quit()

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self._quit()

                if event.key == pygame.K_p and not self.game_over:
                    self.paused = not self.paused

                if self.game_over and event.key == pygame.K_r:
                    self._new_game()
                    return

                if not self.game_over and not self.paused:
                    if event.key == pygame.K_q:
                        self._use_item(self.paddle_l, self.paddle_r)
                    if event.key == pygame.K_RETURN:
                        self._use_item(self.paddle_r, self.paddle_l)

    def handle_held_keys(self):
        """Continuous paddle movement from held keys."""
        if self.paused or self.game_over:
            return
        keys = pygame.key.get_pressed()
        if keys[pygame.K_w]:    self.paddle_l.move(-self.paddle_l.speed)
        if keys[pygame.K_s]:    self.paddle_l.move(+self.paddle_l.speed)
        if keys[pygame.K_UP]:   self.paddle_r.move(-self.paddle_r.speed)
        if keys[pygame.K_DOWN]: self.paddle_r.move(+self.paddle_r.speed)

    # ── Item activation ────────────────────────────────────────────────────────

    def _use_item(self, user: Paddle, opponent: Paddle):
        """Activate the item currently held by `user`."""
        if not user.item:
            return

        if user.item == "missile":
            # Fire one missile per key press; consume when ammo runs out
            direction = 1 if user.is_left else -1
            mx    = user.rect.right if user.is_left else user.rect.left - MISSILE_W
            color = C_MSL_L if user.is_left else C_MSL_R
            self.missiles.append(Missile(mx, user.rect.centery, direction, color))
            user.ammo -= 1
            if user.ammo <= 0:
                user.item = None

        elif user.item == "long_paddle":
            # Self buff: temporarily increases own paddle height
            user.set_height(PAD_EXT_H)
            user.eff_timer = EFFECT_DUR
            user.item = None

        elif user.item == "short_paddle":
            # Opponent debuff: temporarily shrinks enemy paddle
            opponent.set_height(PAD_SHORT_H)
            opponent.eff_timer = EFFECT_DUR
            user.item = None

    # ── Logic ─────────────────────────────────────────────────────────────────

    def update(self, dt: float):
        if self.paused or self.game_over:
            return

        self.paddle_l.update(dt)
        self.paddle_r.update(dt)

        # Ball physics & collision
        result = self.ball.move_and_collide(
            [self.paddle_l, self.paddle_r], self.bricks
        )
        if result == "right_score":
            self.scores[1] += 1
            self._on_score()
            return
        elif result == "left_score":
            self.scores[0] += 1
            self._on_score()
            return

        # Missile movement & collisions
        for m in list(self.missiles):
            m.update()
            if m.off_screen:
                self.missiles.remove(m)
                continue
            # Destroy bricks
            for brick in list(self.bricks):
                if m.rect.colliderect(brick.rect):
                    self.bricks.remove(brick)
                    if m in self.missiles:
                        self.missiles.remove(m)
                    break
            # Hit opponent paddle — slow their speed by 10 % per hit
            for pad in (self.paddle_l, self.paddle_r):
                if m in self.missiles and m.rect.colliderect(pad.rect):
                    pad.apply_missile_hit()
                    self.missiles.remove(m)
                    break

        # Item box spawn — both sides simultaneously so each player gets one
        self.item_timer -= dt
        if self.item_timer <= 0 and not self.item_boxes:
            self.item_boxes = [ItemBox('left'), ItemBox('right')]
            self.item_timer = ITEM_INTERVAL

        # Item box pickup — left paddle can only reach left box, right paddle right box
        for box in list(self.item_boxes):
            for pad in (self.paddle_l, self.paddle_r):
                if pad.rect.colliderect(box.rect):
                    pad.pick_item(box.item_type)
                    self.item_boxes.remove(box)
                    break

    def _on_score(self):
        if max(self.scores) >= WIN_SCORE:
            self.game_over = True
            self.winner    = "Left" if self.scores[0] > self.scores[1] else "Right"
        else:
            self._reset_round()

    # ── Rendering ─────────────────────────────────────────────────────────────

    def draw(self):
        surf = self.screen
        surf.fill(C_BG)

        # Dashed centre line
        for y in range(0, H, 22):
            pygame.draw.rect(surf, C_MID, (W // 2 - 1, y, 2, 12))

        # Game objects
        for brick in self.bricks:
            brick.draw(surf)
        self.paddle_l.draw(surf)
        self.paddle_r.draw(surf)
        self.ball.draw(surf)
        for box in self.item_boxes:
            box.draw(surf, self.font_md)
        for m in self.missiles:
            m.draw(surf)

        # Item HUD panels (bottom corners)
        self._draw_item_hud(surf)

        # Scores
        sl = self.font_lg.render(str(self.scores[0]), True, C_HUD)
        sr = self.font_lg.render(str(self.scores[1]), True, C_HUD)
        surf.blit(sl, (W // 4      - sl.get_width() // 2, 8))
        surf.blit(sr, (3 * W // 4  - sr.get_width() // 2, 8))

        # Bottom hints
        if not self.game_over and not self.paused:
            hint = self.font_sm.render(
                "W/S  ↑/↓: move   Q/ENTER: item   P: pause   ESC: quit",
                True, C_HINT)
            surf.blit(hint, (W // 2 - hint.get_width() // 2, H - 20))
            if not self.item_boxes:
                t = self.font_sm.render(
                    f"Next item in: {self.item_timer:.1f}s", True, C_HINT)
                surf.blit(t, (W // 2 - t.get_width() // 2, H - 40))

        # Pause overlay
        if self.paused:
            self._draw_overlay("PAUSED", "P to resume")

        # Game-over overlay
        if self.game_over:
            self._draw_overlay(f"{self.winner} Player Wins!", "R to restart")

        pygame.display.flip()

    def _draw_item_hud(self, surf):
        """
        Draw the held-item indicator for each player in the bottom corners.

        Left  player → bottom-left  corner
        Right player → bottom-right corner

        Missile     : small missile icon pointing right + "× N" ammo count
        Long paddle : green  + symbol (self buff)
        Short paddle: red    − symbol (opponent debuff)
        """
        PW, PH = 108, 66   # panel width / height

        for pad in (self.paddle_l, self.paddle_r):
            if not pad.item:
                continue

            px = 8 if pad.is_left else W - PW - 8
            py = H - PH - 8
            panel = pygame.Rect(px, py, PW, PH)
            cx, cy = px + PW // 2, py + PH // 2

            # Panel background
            pygame.draw.rect(surf, (22, 22, 45), panel, border_radius=7)
            pygame.draw.rect(surf, (70, 70, 100), panel, 1, border_radius=7)

            if pad.item == "missile":
                color = (255, 120, 180)   # pink — item-held indicator only; fired missiles keep their red/blue
                # ── Missile icon (body + arrowhead, always pointing right) ──
                mw, mh = 32, 9
                mx = cx - mw // 2 - 6
                my = cy - 14
                pygame.draw.rect(surf, color, (mx, my, mw, mh), border_radius=3)
                tip = mx + mw
                pygame.draw.polygon(surf, color, [
                    (tip,      my + mh // 2),
                    (tip + 10, my - 1),
                    (tip + 10, my + mh + 1),
                ])
                # ── Ammo count ──
                lbl = self.font_sm.render(f"\u00d7 {pad.ammo}", True, C_HUD)
                surf.blit(lbl, lbl.get_rect(center=(cx, cy + 16)))

            elif pad.item == "long_paddle":
                # ── Green + symbol (self buff) ──
                color = (80, 230, 130)
                bw, bh = 32, 9
                pygame.draw.rect(surf, color,
                                 (cx - bw // 2, cy - bh // 2, bw, bh),
                                 border_radius=2)
                pygame.draw.rect(surf, color,
                                 (cx - bh // 2, cy - bw // 2, bh, bw),
                                 border_radius=2)

            elif pad.item == "short_paddle":
                # ── Red − symbol (opponent debuff) ──
                color = (230, 80, 80)
                bw, bh = 32, 9
                pygame.draw.rect(surf, color,
                                 (cx - bw // 2, cy - bh // 2, bw, bh),
                                 border_radius=2)

    def _draw_overlay(self, line1: str, line2: str):
        overlay = pygame.Surface((W, H), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 160))
        self.screen.blit(overlay, (0, 0))
        t1 = self.font_lg.render(line1, True, C_WIN)
        t2 = self.font_md.render(line2, True, C_HUD)
        self.screen.blit(t1, t1.get_rect(center=(W // 2, H // 2 - 35)))
        self.screen.blit(t2, t2.get_rect(center=(W // 2, H // 2 + 25)))

    # ── Main loop ─────────────────────────────────────────────────────────────

    def run(self):
        while True:
            dt = self.clock.tick(FPS) / 1000.0
            self.handle_events()
            self.handle_held_keys()
            self.update(dt)
            self.draw()

    @staticmethod
    def _quit():
        pygame.quit()
        sys.exit()


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    Game().run()
