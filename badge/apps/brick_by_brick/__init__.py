"""Badge launcher entry point."""

import os
import sys


APP_DIR = "/system/apps/brick_by_brick"
os.chdir(APP_DIR)
sys.path.insert(0, APP_DIR)

from stack_rules import Game, STEP_MS
from stack_controls import Controls
from stack_display import Display


badge.mode(HIRES | VSYNC)
previous_autorotate = badge.autorotate()
previous_flip = badge.rotate_180()
badge.autorotate(False)
badge.rotate_180(False)
screen.antialias = image.OFF

game = Game()
controls = Controls(badge, BUTTON_UP, BUTTON_DOWN, BUTTON_LEFT, BUTTON_RIGHT,
                    BUTTON_SELECT, BUTTON_MENU, BUTTON_BACK)
display = Display(screen, color, font, mat3, vec2)
remainder = 0


def update():
    global remainder
    elapsed = min(100, badge.ticks_delta)
    if controls.poll(game, elapsed):
        remainder = 0
    else:
        remainder += elapsed
        soft = controls.soft_drop()
        while remainder >= STEP_MS:
            game.tick(soft)
            remainder -= STEP_MS
    display.draw(game)


def on_exit():
    badge.rotate_180(previous_flip)
    badge.autorotate(previous_autorotate)


run(update)
on_exit()
