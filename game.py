"""Evade the Falling Rubble - Python Arcade + SQLite. Run: python3 game.py"""
import math
import random
import sqlite3
import arcade
import os
import sys

if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
    os.chdir(sys._MEIPASS)

import os
import sys
from pathlib import Path

if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
    os.chdir(sys._MEIPASS)

save_folder = Path.home() / "Library" / "Application Support" / "Rubble"
save_folder.mkdir(parents=True, exist_ok=True)
DB = str(save_folder / "rubble.db")


W, H = 600, 700
DB = "rubble.db"
COLORS = [("Red", (217, 79, 61)), ("Blue", (61, 139, 217)), ("Green", (76, 191, 122)),
          ("Yellow", (230, 195, 74)), ("Purple", (166, 95, 214)), ("Silver", (207, 216, 220))]
DIFFS = {"Easy": (2.2, 0.9, 0.02), "Normal": (3.0, 0.6, 0.04), "Hard": (4.0, 0.38, 0.07)}  # speed, spawn secs, ramp
RANKS = [(0, "Lieutenant"),(100, "Petty Officer"), (300, "Captain"), (600, "Commodore"), (800, "Rear Admiral"), (1000, "Vice Admiral"), (1500, "Admiral"), (2500, "Fleet Admiral")]
FOAM, FLARE, MUTE = (232, 241, 238), (255, 138, 61), (143, 176, 184)


def rank_for(score):
    return [r for s, r in RANKS if score >= s][-1]


def db_init():
    with sqlite3.connect(DB) as c:
        c.execute("""CREATE TABLE IF NOT EXISTS scores (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, score INTEGER, rank TEXT,
            difficulty TEXT, color TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")


def db_save(name, score, rank, diff, color):
    with sqlite3.connect(DB) as c:
        c.execute("INSERT INTO scores (name,score,rank,difficulty,color) VALUES (?,?,?,?,?)",
                  (name, score, rank, diff, color))


def db_top(n=10):
    with sqlite3.connect(DB) as c:
        return c.execute("SELECT name,score,rank,difficulty FROM scores ORDER BY score DESC LIMIT ?", (n,)).fetchall()


class Game(arcade.Window):
    def __init__(self):
        super().__init__(W, H, "Evade the Falling Rubble")
        db_init()
        self.state = "name"
        self.name, self.ci, self.di = "", 0, 1
        self.keys = set()
        self.t = 0.0

    # ---------- round setup ----------
    def start_round(self):
        d = list(DIFFS)[self.di]
        self.speed, self.spawn_gap, self.ramp = DIFFS[d]
        self.sx, self.sy = W / 2, 90
        self.rubble, self.score, self.hits = [], 0, 0
        self.spawn_t, self.inv = 0.0, 0.0
        self.state = "play"

    def end_round(self):
        d, (cn, _) = list(DIFFS)[self.di], COLORS[self.ci]
        self.rank = rank_for(self.score)
        db_save(self.name, self.score, self.rank, d, cn)
        self.top = db_top()
        self.state = "over"

    # ---------- input ----------
    def on_text(self, text):
        if self.state == "name" and text.isprintable() and len(self.name) < 14:
            self.name += text

    def on_key_press(self, key, mod):
        K = arcade.key
        self.keys.add(key)
        if key == K.ESCAPE:
            arcade.exit()
        if self.state == "name":
            if key == K.BACKSPACE:
                self.name = self.name[:-1]
            elif key in (K.ENTER, K.NUM_ENTER) and self.name.strip():
                self.name = self.name.strip()
                self.state = "setup"
        elif self.state == "setup":
            if key == K.LEFT: self.ci = (self.ci - 1) % len(COLORS)
            elif key == K.RIGHT: self.ci = (self.ci + 1) % len(COLORS)
            elif key == K.UP: self.di = (self.di - 1) % len(DIFFS)
            elif key == K.DOWN: self.di = (self.di + 1) % len(DIFFS)
            elif key in (K.ENTER, K.NUM_ENTER): self.start_round()
        elif self.state == "over" and key in (K.ENTER, K.NUM_ENTER):
            self.state = "setup"

    def on_key_release(self, key, mod):
        self.keys.discard(key)

    # ---------- update ----------
    def on_update(self, dt):
        self.t += dt
        if self.state != "play":
            return
        K, v = arcade.key, 320 * dt
        if K.LEFT in self.keys or K.A in self.keys: self.sx -= v
        if K.RIGHT in self.keys or K.D in self.keys: self.sx += v
        if K.UP in self.keys or K.W in self.keys: self.sy += v
        if K.DOWN in self.keys or K.S in self.keys: self.sy -= v
        self.sx = max(24, min(W - 24, self.sx))
        self.sy = max(50, min(H * 0.55, self.sy))
        self.inv = max(0.0, self.inv - dt)
        self.speed += self.ramp * dt

        self.spawn_t -= dt
        if self.spawn_t <= 0:
            r = random.randint(14, 30)
            self.rubble.append([random.uniform(r, W - r), H + r, r,
                                self.speed * random.uniform(0.8, 1.4) * 60])
            self.spawn_t = self.spawn_gap * random.uniform(0.6, 1.4)

        for b in self.rubble[:]:
            b[1] -= b[3] * dt
            if abs(b[0] - self.sx) < b[2] + 20 and abs(b[1] - self.sy) < b[2] + 38:
                self.rubble.remove(b)
                if self.inv <= 0:
                    self.hits += 1
                    self.inv = 0.9
                    if self.hits >= 3:
                        return self.end_round()
            elif b[1] + b[2] < 0:
                self.rubble.remove(b)
                self.score += 10

    # ---------- drawing ----------
    def text(self, s, x, y, size=18, color=FOAM, anchor="center"):
        arcade.draw_text(s, x, y, color, size, anchor_x=anchor, anchor_y="center")

    def draw_ship(self, x, y, color):
        arcade.draw_polygon_filled([(x, y + 40), (x + 23, y + 12), (x + 19, y - 40),
                                    (x - 19, y - 40), (x - 23, y + 12)], color)
        arcade.draw_lrbt_rectangle_filled(x - 11, x + 11, y - 12, y + 6, (0, 0, 0, 80))
        arcade.draw_lrbt_rectangle_filled(x - 4, x + 4, y - 6, y + 10, FOAM)

    def on_draw(self):
        self.clear((10, 34, 48))
        for i in range(14):  # animated waves
            pts = [(x, i * 52 + 20 + math.sin(x / 38 + self.t * 1.4 + i) * 5) for x in range(0, W + 1, 15)]
            arcade.draw_line_strip(pts, (232, 241, 238, 30), 2)
        col = COLORS[self.ci][1]

        if self.state == "name":
            self.text("EVADE THE FALLING RUBBLE", W / 2, 520, 28, FLARE)
            self.text("Type your name, then press ENTER", W / 2, 440, 16, MUTE)
            self.text(self.name + ("|" if int(self.t * 2) % 2 else " "), W / 2, 380, 28)
        elif self.state == "setup":
            self.text(f"Ahoy, {self.name}!", W / 2, 580, 28, FLARE)
            self.text("LEFT / RIGHT  choose ship colour", W / 2, 520, 15, MUTE)
            self.draw_ship(W / 2, 410, col)
            self.text(COLORS[self.ci][0], W / 2, 340, 18)
            self.text("UP / DOWN  choose difficulty", W / 2, 270, 15, MUTE)
            for i, d in enumerate(DIFFS):
                self.text(("> " if i == self.di else "  ") + d, W / 2, 230 - i * 36, 22,
                          FLARE if i == self.di else FOAM)
            self.text("Press ENTER to set sail", W / 2, 80, 18)
        elif self.state == "play":
            for x, y, r, _ in self.rubble:
                arcade.draw_circle_filled(x, y, r, (107, 93, 82))
                arcade.draw_circle_outline(x, y, r, FLARE, 2)
                arcade.draw_circle_filled(x - r * .3, y + r * .2, r * .3, (80, 68, 60))
            if self.inv <= 0 or int(self.inv * 12) % 2:
                self.draw_ship(self.sx, self.sy, col)
            self.text(f"Score: {self.score}", 16, H - 24, 18, anchor="left")
            self.text("Hull: " + "O" * (3 - self.hits) + "x" * self.hits, W - 16, H - 24, 18, anchor="right")
        else:
            self.text("YOUR SHIP HAS SUNK!!", W / 2, 600, 28, FLARE)
            self.text(f"{self.name}, your score: {self.score} points", W / 2, 540, 20)
            self.text(f"Rank: {self.rank}", W / 2, 490, 30, FLARE)
            self.text("Top captains", W / 2, 420, 16, MUTE)
            for i, (n, s, r, d) in enumerate(self.top):
                self.text(f"{i + 1}. {n}  {s}  {r}  ({d})", W / 2, 385 - i * 30, 16)
            self.text("ENTER: Try again   ESC: Quit", W / 2, 50, 16)


if __name__ == "__main__":
    Game()
    arcade.run()
