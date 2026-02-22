#!/usr/bin/env python3
"""
record.py — Play Super Pong for RECORD_SEC seconds, then auto-save demo.gif.

Usage:
    pip install Pillow
    cd super_pong
    python record.py

Play normally. After RECORD_SEC seconds the GIF is saved and the game keeps
running so you can quit at leisure (ESC).
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pygame
from PIL import Image

import main as G   # the Super Pong game module

# ── Recording settings ────────────────────────────────────────────────────────
RECORD_SEC  = 10     # seconds of gameplay to capture
GIF_FPS     = 12     # frame rate of the output GIF (lower = smaller file)
SCALE       = 0.5    # downsample factor (0.5 = half size → smaller file)
OUT_PATH    = os.path.join(os.path.dirname(os.path.abspath(__file__)), "demo.gif")


class RecordingGame(G.Game):
    """Subclass that intercepts the game loop to capture frames."""

    def __init__(self):
        super().__init__()
        self._frames    = []
        self._elapsed   = 0.0
        self._tick_acc  = 0.0
        self._recording = True
        self._saved     = False
        self._interval  = 1.0 / GIF_FPS
        self._out_w     = int(G.W * SCALE)
        self._out_h     = int(G.H * SCALE)
        print(f"[record] Recording {RECORD_SEC}s at {GIF_FPS} fps "
              f"→ {self._out_w}×{self._out_h}  output: {OUT_PATH}")

    # Override run() so we can hook into each frame
    def run(self):
        while True:
            dt = self.clock.tick(G.FPS) / 1000.0

            self.handle_events()
            self.handle_held_keys()
            self.update(dt)
            self.draw()           # renders to self.screen and calls display.flip()

            if self._recording:
                self._elapsed  += dt
                self._tick_acc += dt

                # Sample at GIF_FPS (skip surplus game frames)
                while self._tick_acc >= self._interval:
                    self._tick_acc -= self._interval
                    self._capture_frame()

                if self._elapsed >= RECORD_SEC and not self._saved:
                    self._recording = False
                    self._save_gif()

    def _capture_frame(self):
        """Copy the current display surface into a PIL Image."""
        raw = pygame.image.tostring(self.screen, "RGB")
        img = Image.frombytes("RGB", (G.W, G.H), raw)
        if SCALE != 1.0:
            img = img.resize((self._out_w, self._out_h), Image.LANCZOS)
        self._frames.append(img)

    def _save_gif(self):
        self._saved = True
        n = len(self._frames)
        print(f"[record] Saving {n} frames → {OUT_PATH}  (this may take a moment…)")
        self._frames[0].save(
            OUT_PATH,
            save_all=True,
            append_images=self._frames[1:],
            duration=int(1000 / GIF_FPS),
            loop=0,
            optimize=True,
        )
        size_mb = os.path.getsize(OUT_PATH) / 1_048_576
        print(f"[record] Saved! {size_mb:.1f} MB  —  game still running, ESC to quit.")


if __name__ == "__main__":
    RecordingGame().run()
