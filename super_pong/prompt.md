# Python Pong-Style Game with Bricks & Items
Game Design & Code Generation Prompt

---

## 1. Goal

Create a 2-player Pong-style game in Python with the following features:

- Classic Pong mechanics (two paddles, one ball)
- Randomly placed destructible bricks between players
- Game parameters configurable via `config.yaml`
- Ball acceleration over time
- Pong-style angle control on collisions
- Periodic random item boxes that grant special abilities
- First player to reach **5 points** wins

The game must be fully playable immediately after running.

---

## 2. Platform & Libraries

- Language: Python 3
- Library: pygame
- Configuration: config.yaml (loaded at game start)
- Game loop: ~60 FPS

---

## 3. Controls

### Paddle Movement

| Player | Up | Down |
|------|----|------|
| Left Player | W | S |
| Right Player | ↑ | ↓ |

### Item Activation

| Player | Activate Item |
|------|---------------|
| Left Player | Q |
| Right Player | ENTER |

---

## 4. Game Objects & Rules

### 4.1 Paddles

- Move only vertically
- Identical initial length
- Cannot move outside the screen
- Can be temporarily resized by items:
  - Long Paddle (self buff)
  - Short Paddle (opponent debuff)

Resizing duration must be configurable via `config.yaml`.

---

### 4.2 Ball (Physics)

- Represented by position (x, y) and velocity (vx, vy)
- Starts at the centre of the screen
- Initial speed loaded from `config.yaml`
- Initial direction is random

#### Collisions

- Top / Bottom Wall → reflect vy
- Paddle → reflect vx and apply Pong-style angle control
- Brick → brick disappears, ball reflects with angle control

#### Pong-Style Angle Control

offset = (ball_y − collider_center_y) / (collider_height / 2)

Clamp offset to [-1, 1]

angle = offset × MAX_REFLECTION_ANGLE

Velocity is updated using trigonometry while preserving speed magnitude.

#### Acceleration Rule

Each collision with a wall, paddle, or brick multiplies ball speed by **1.05**.

#### Vertical Speed Cap

After every collision, `|vy|` is clamped to **90 % of paddle speed**:

```
max_vy = paddle_speed × 0.90
if |vy| > max_vy:
    vy = sign(vy) × max_vy
    vx = sign(vx) × sqrt(speed² − max_vy²)   # preserve speed magnitude
```

This guarantees the ball is always catchable by a paddle moving at full speed,
regardless of how fast the ball has become.

---

### 4.3 Bricks (Obstacles)

- Spawned randomly in the central area
- Quantity loaded from `config.yaml`
- Must not overlap with each other or paddles
- On collision:
  - Brick is removed
  - Ball reflects with angle control

---

### 4.4 Scoring & Win Condition

- Ball passes left boundary → Right player +1
- Ball passes right boundary → Left player +1
- Ball resets after each score
- First player to reach 5 points wins
- Display win screen and restart option (R)

---

## 5. Item System (Mario Kart–Style)

### 5.1 Random Item Box

- Spawns every 10 seconds
- Appears adjacent to a **randomly chosen paddle** (left or right side), at a random vertical position
  - The box half-overlaps the paddle's x-range
  - The player must move their paddle **up or down** to align with the box and pick it up
- Visual style:
  - Square box
  - Question mark (?) icon

If a paddle touches the item box:
- Box disappears
- Player receives one random item

---

### 5.2 Item Types

#### Missile Item

- Player gains 5 missiles
- Activated by:
  - Left player: Q
  - Right player: ENTER
- Missiles:
  - Travel horizontally toward the opponent
  - Destroy bricks on collision
  - Can hit opponent paddle (no scoring effect)
- **HUD indicator** (bottom corner): missile icon + remaining count `× N`

#### Long Paddle (Self Buff)

- Temporarily increases the player’s paddle length
- Duration configurable via `config.yaml`
- **HUD indicator** (bottom corner): green **+** symbol

#### Short Paddle (Opponent Debuff)

- Temporarily reduces opponent paddle length
- Duration configurable via `config.yaml`
- **HUD indicator** (bottom corner): red **−** symbol

---

## 6. Configuration File (config.yaml)

The game must load all tunable parameters from a config.yaml file.

Configuration structure:

- game: win_score, fps
- ball: initial_speed, speed_increase_factor, max_reflection_angle_deg
- bricks: count
- items: spawn_interval_sec, paddle_effect_duration_sec
- paddle: base_height, extended_height, shortened_height, speed

---

## 7. Code Structure Requirements

- Single runnable Python file (e.g. main.py)
- Loads values from config.yaml
- Object-oriented design with:
  - Game
  - Paddle
  - Ball
  - Brick
  - ItemBox
  - Missile
- Separation of input, logic, rendering
- Rectangle-based collision detection
- Prevent tunnelling at high speeds

---

## 8. Deliverables

1. Fully working Python game using pygame
2. Compatible with config.yaml
3. Immediately playable
4. Clear comments on physics, angle control, item effects
5. No placeholder or pseudo-code

---

## 8b. Item HUD Display

Each player's currently held item is displayed in the bottom corner of the screen:

| Player | Position |
|---|---|
| Left player | Bottom-left corner |
| Right player | Bottom-right corner |

| Item | Visual |
|---|---|
| Missile | Missile icon (body + arrowhead) + `× N` ammo count |
| Long Paddle | Green **+** symbol |
| Short Paddle | Red **−** symbol |

The panel is hidden when the player holds no item.

---

## 9. Optional Enhancements

- Sound effects
- Item activation visual effects
- Missile animations
- Pause functionality (P)

---

End of Prompt
