# Super Pong

A 2-player Pong-style game built with Python and pygame — featuring destructible bricks, power-up items, missile combat, and classic arcade physics.

![Super Pong demo](demo.gif)

---

## Requirements

- Python 3.8+
- pygame
- pyyaml

```bash
pip install pygame pyyaml
```

---

## How to Run

```bash
python main.py
```

---

## Controls

| Action | Left Player | Right Player |
|---|---|---|
| Move Up | `W` | `↑` |
| Move Down | `S` | `↓` |
| Use Item | `Q` | `Enter` |

| Key | Action |
|---|---|
| `P` | Pause / Unpause |
| `R` | Restart *(game-over screen)* |
| `ESC` | Quit |

---

## Rules

- Two paddles, one ball, bricks scattered in the centre
- Ball passes the **left** boundary → **Right player** scores
- Ball passes the **right** boundary → **Left player** scores
- **First to 5 points wins**
- Ball and bricks reset after each point

---

## Ball Physics

- Starts at the centre of the screen with a random direction
- **Pong-style angle control** on every paddle or brick hit:
  ```
  offset = (ball_y − collider_centre_y) / (collider_height / 2)   # clamped to [-1, 1]
  angle  = offset × MAX_REFLECTION_ANGLE
  ```
- **Accelerates** on every collision (wall, paddle, or brick) — factor configurable in `config.yaml`
- **Vertical speed capped at 90 % of paddle speed** — the ball is always catchable no matter how fast it gets
- **Max speed configurable** as a percentage of paddle speed (`max_speed_pct_of_paddle`)
- Sub-step movement prevents tunnelling at high speeds

---

## Item System

A **?** box spawns periodically — one on each side simultaneously. Move your paddle up or down to align with the box and pick it up, then press your item key to activate it.

Your held item is shown in the **bottom corner** of the screen (left player → bottom-left, right player → bottom-right).

| Item | HUD | Key | Effect |
|---|---|---|---|
| **Missile** | pink missile icon + `× N` | `Q` / `Enter` | Fire up to 5 missiles one at a time. Missiles travel horizontally, destroy bricks, and **slow the opponent's paddle by 10 % per hit** for a limited time. |
| **Long Paddle** | green **+** | `Q` / `Enter` | Temporarily increases your own paddle height. |
| **Short Paddle** | red **−** | `Q` / `Enter` | Temporarily shrinks the opponent's paddle. |

> Missile slowdown stacks with each hit (max −90 %). The affected paddle turns red as a visual cue and fully recovers after the effect timer expires.

---

## Configuration

All tunable parameters live in `config.yaml`:

```yaml
game:
  win_score: 5        # points needed to win
  fps: 60

ball:
  initial_speed: 5
  speed_increase_factor: 1.05
  max_reflection_angle_deg: 75

bricks:
  count: 15

items:
  spawn_interval_sec: 10
  paddle_effect_duration_sec: 5

paddle:
  base_height: 100
  extended_height: 150   # long paddle buff
  shortened_height: 50   # short paddle debuff
  speed: 7
```

---

## Code Structure

```
main.py
├── Game      — main loop, input handling, score/round management
├── Paddle    — vertical movement, item inventory, size effects
├── Ball      — physics, angle-controlled reflection, sub-step collision
├── Brick     — destructible obstacle
├── ItemBox   — random power-up pickup
└── Missile   — horizontally-flying projectile
```

All game parameters are loaded from `config.yaml` at startup — no code changes needed to tweak gameplay.
