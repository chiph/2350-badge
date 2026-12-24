"""Hardware-independent rules for Brick by Brick."""

import random


COLS = 10
ROWS = 20
HIDDEN = 2
HEIGHT = ROWS + HIDDEN
STEP_MS = 10
LOCK_MS = 400
MAX_RESETS = 12
CLEAR_MS = 180
SOFT_MS = 50

TITLE, PLAY, PAUSED, OVER = range(4)


# Piece IDs are 1-based; zero represents an empty board cell.
def rotations(cells, edge):
    states = [cells]
    for _ in range(3):
        cells = tuple((edge - y, x) for x, y in cells)
        states.append(cells)
    return tuple(states)


SHAPES = (
    (),
    rotations(((0, 1), (1, 1), (2, 1), (3, 1)), 3),  # I
    (((1, 0), (2, 0), (1, 1), (2, 1)),) * 4,  # O
    rotations(((1, 0), (0, 1), (1, 1), (2, 1)), 2),  # T
    rotations(((1, 0), (2, 0), (0, 1), (1, 1)), 2),  # S
    rotations(((0, 0), (1, 0), (1, 1), (2, 1)), 2),  # Z
    rotations(((0, 0), (0, 1), (1, 1), (2, 1)), 2),  # J
    rotations(((2, 0), (0, 1), (1, 1), (2, 1)), 2),  # L
)
KICKS = ((0, 0), (-1, 0), (1, 0), (0, -1), (-1, -1), (1, -1))
I_KICKS = KICKS + ((-2, 0), (2, 0), (0, -2), (-2, -1), (2, -1))
LINE_POINTS = (0, 100, 300, 500, 800)


class Game:
    def __init__(self, randrange=None):
        self.randrange = random.randrange if randrange is None else randrange
        self.board = bytearray(HEIGHT * COLS)
        self.empty = bytes(len(self.board))
        self.bag = bytearray(7)
        self.start()
        self.state = TITLE

    def start(self):
        self.board[:] = self.empty
        self.state = PLAY
        self.score = self.lines = 0
        self.level = 1
        self.gravity_ms = 800
        self.clear_mask = self.clear_ms = 0
        self.bag_index = 7
        self.next_piece = self.draw_piece()
        self.spawn()

    def draw_piece(self):
        if self.bag_index == 7:
            for i in range(7):
                self.bag[i] = i + 1
            for i in range(6, 0, -1):
                j = self.randrange(i + 1)
                self.bag[i], self.bag[j] = self.bag[j], self.bag[i]
            self.bag_index = 0
        piece = self.bag[self.bag_index]
        self.bag_index += 1
        return piece

    def spawn(self):
        self.piece = self.next_piece
        self.next_piece = self.draw_piece()
        self.x = 3
        self.y = HIDDEN - 1
        self.rotation = 0
        self.fall_elapsed = self.ground_elapsed = self.resets = 0
        if not self.fits(self.x, self.y, self.rotation):
            self.piece = 0
            self.state = OVER
        else:
            self.update_landing()

    def fits(self, x, y, rotation):
        for dx, dy in SHAPES[self.piece][rotation]:
            col, row = x + dx, y + dy
            if col < 0 or col >= COLS or row < 0 or row >= HEIGHT:
                return False
            if self.board[row * COLS + col]:
                return False
        return True

    def update_landing(self):
        self.landing = self.y
        while self.fits(self.x, self.landing + 1, self.rotation):
            self.landing += 1

    def reposition(self, x, y, rotation):
        grounded = self.y == self.landing
        self.x, self.y, self.rotation = x, y, rotation
        self.update_landing()
        if grounded and self.resets < MAX_RESETS:
            self.resets += 1
            self.ground_elapsed = 0

    def move(self, direction):
        if self.state == PLAY and self.piece and self.fits(self.x + direction, self.y, self.rotation):
            self.reposition(self.x + direction, self.y, self.rotation)
            return True
        return False

    def rotate(self, direction):
        if self.state != PLAY or not self.piece or self.piece == 2:
            return False
        rotation = (self.rotation + direction) & 3
        for dx, dy in I_KICKS if self.piece == 1 else KICKS:
            if self.fits(self.x + dx, self.y + dy, rotation):
                self.reposition(self.x + dx, self.y + dy, rotation)
                return True
        return False

    def hard_drop(self):
        if self.state == PLAY and self.piece:
            self.score += 2 * (self.landing - self.y)
            self.y = self.landing
            self.lock()

    def lock(self):
        visible = False
        for dx, dy in SHAPES[self.piece][self.rotation]:
            row = self.y + dy
            self.board[row * COLS + self.x + dx] = self.piece
            if row >= HIDDEN:
                visible = True
        self.piece = 0
        if not visible:
            self.state = OVER
            return

        cleared = 0
        # Hidden rows share the board and move down with the visible stack.
        for row in range(HEIGHT):
            offset = row * COLS
            for col in range(COLS):
                if not self.board[offset + col]:
                    break
            else:
                self.clear_mask |= 1 << row
                cleared += 1
        if not cleared:
            self.spawn()
            return

        self.clear_ms = CLEAR_MS
        self.score += LINE_POINTS[cleared] * self.level
        self.lines += cleared
        level = 1 + self.lines // 10
        if level != self.level:
            self.level = level
            self.gravity_ms = max(70, self.gravity_ms * 85 // 100)

    def finish_clear(self):
        write = HEIGHT - 1
        for read in range(HEIGHT - 1, -1, -1):
            if not self.clear_mask & (1 << read):
                if write != read:
                    for col in range(COLS):
                        self.board[write * COLS + col] = self.board[read * COLS + col]
                write -= 1
        for i in range((write + 1) * COLS):
            self.board[i] = 0
        self.clear_mask = 0
        self.spawn()

    def tick(self, soft_drop=False):
        if self.state != PLAY:
            return
        if self.clear_ms:
            self.clear_ms -= STEP_MS
            if self.clear_ms == 0:
                self.finish_clear()
            return
        if self.y == self.landing:
            self.ground_elapsed += STEP_MS
            if self.ground_elapsed >= LOCK_MS:
                self.lock()
            return

        self.fall_elapsed += STEP_MS
        interval = min(self.gravity_ms, SOFT_MS) if soft_drop else self.gravity_ms
        if self.fall_elapsed >= interval:
            # Switching to soft drop never turns previously accrued time into a burst.
            self.fall_elapsed = min(self.fall_elapsed - interval, STEP_MS - 1)
            self.y += 1
            if soft_drop:
                self.score += 1
