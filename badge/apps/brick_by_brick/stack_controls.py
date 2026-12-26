"""Badge input adapter; pad directions stay relative to the case."""

from stack_rules import TITLE, PLAY, PAUSED, OVER


class Controls:
    def __init__(self, badge, up, down, left, right, select, menu, back):
        self.badge = badge
        self.pad = badge.pad
        self.buttons = badge.buttons
        self.up, self.down, self.left, self.right = up, down, left, right
        self.select, self.menu, self.back = select, menu, back
        self.direction = 0
        self.repeat_ms = 0

    def poll(self, game, elapsed):
        if game.state in (TITLE, OVER):
            if self.badge.pressed(self.select):
                game.start()
                self.direction = 0
                return True
            return False
        if self.badge.pressed(self.menu):
            game.state = PAUSED if game.state == PLAY else PLAY
            self.direction = 0
            return True
        if game.state == PAUSED:
            if self.pad.pressed(self.back):
                game.start()
                return True
            return False

        # The case's physical Down is on the player's left in portrait.
        direction = self.buttons.held(self.up) - self.buttons.held(self.down)
        if direction != self.direction:
            self.direction = direction
            self.repeat_ms = 160
            if direction:
                game.move(direction)
        elif direction:
            self.repeat_ms -= elapsed
            while self.repeat_ms <= 0:
                game.move(direction)
                self.repeat_ms += 55

        if self.pad.pressed(self.up):
            game.rotate(1)
        elif self.pad.pressed(self.down):
            game.rotate(-1)
        if self.pad.pressed(self.right):
            game.hard_drop()
            return True
        return False

    def soft_drop(self):
        return self.pad.held(self.left)
