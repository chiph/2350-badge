"""Draw portrait coordinates onto the badge's landscape framebuffer."""

from stack_rules import COLS, ROWS, HIDDEN, SHAPES, TITLE, PAUSED, OVER


class Display:
    def __init__(self, screen, color, font, mat3, vec2):
        self.screen = screen
        self.mat3 = mat3
        self.origin = vec2(0, 0)
        self.text_transforms = {}
        self.width = screen.height
        self.height = screen.width
        self.cell = (self.height - 40) // ROWS
        self.left, self.top = 16, 24
        self.hud = self.left + COLS * self.cell + 16
        self.small_font = font.smart
        self.large_font = font.sins
        self.background = color.rgb(13, 19, 33)
        self.well = color.rgb(5, 9, 20)
        self.border = color.rgb(55, 71, 98)
        self.text_color = color.rgb(241, 247, 255)
        self.muted = color.rgb(160, 181, 212)
        self.accent = color.rgb(108, 235, 208)
        self.ghost = color.rgb(62, 84, 114)
        self.palette = tuple(color.rgb(*rgb) for rgb in (
            (25, 35, 53), (44, 201, 235), (255, 218, 87), (189, 108, 240),
            (90, 224, 144), (245, 102, 125), (95, 142, 252), (255, 159, 71),
        ))
        self.score = self.level = self.lines = -1

    def rect(self, x, y, w, h, pen):
        self.screen.pen = pen
        self.screen.rectangle(y, self.width - x - w, h, w)

    def text(self, value, x, y, pen, large=False, center=False):
        self.screen.font = self.large_font if large else self.small_font
        if center:
            width, _ = self.screen.measure_text(value)
            x -= width // 2
        self.screen.pen = pen
        key = y * self.width + x
        transform = self.text_transforms.get(key)
        if transform is None:
            transform = self.mat3().translate(y, self.width - x).rotate(-90)
            self.text_transforms[key] = transform
        self.screen.text(value, self.origin, transform=transform)

    def block(self, col, row, pen, outline=False):
        y = self.top + row * self.cell
        x = self.left + col * self.cell
        size = self.cell - 1
        self.rect(x, y, size, size, pen)
        if outline:
            self.rect(x + 1, y + 1, size - 2, size - 2, self.well)

    def field(self, game):
        self.rect(self.left - 2, self.top - 2,
                  COLS * self.cell + 3, ROWS * self.cell + 3, self.border)
        self.rect(self.left, self.top, COLS * self.cell, ROWS * self.cell, self.well)
        for row in range(ROWS):
            index = (row + HIDDEN) * COLS
            flash = game.clear_mask & (1 << (row + HIDDEN)) and game.clear_ms % 120 >= 60
            for col in range(COLS):
                piece = game.board[index + col]
                if piece:
                    self.block(col, row, self.text_color if flash else self.palette[piece])
        if game.piece:
            cells = SHAPES[game.piece][game.rotation]
            if game.landing != game.y:
                for dx, dy in cells:
                    row = game.landing + dy - HIDDEN
                    if row >= 0:
                        self.block(game.x + dx, row, self.ghost, outline=True)
            for dx, dy in cells:
                row = game.y + dy - HIDDEN
                if row >= 0:
                    self.block(game.x + dx, row, self.palette[game.piece])
        for col in range(1, COLS):
            self.rect(self.left + col * self.cell - 1, self.top, 1,
                      ROWS * self.cell, self.palette[0])
        for row in range(1, ROWS):
            self.rect(self.left, self.top + row * self.cell - 1,
                      COLS * self.cell, 1, self.palette[0])

    def panel(self, game):
        if self.score != game.score or self.level != game.level or self.lines != game.lines:
            self.score, self.level, self.lines = game.score, game.level, game.lines
            self.values = (str(game.score), str(game.level), str(game.lines))
            self.final_score = "Final score: " + self.values[0]
        x = self.hud
        self.text("NEXT", x, 30, self.accent)
        for dx, dy in SHAPES[game.next_piece][0]:
            self.rect(x + dx * 11, 53 + dy * 11, 10, 10, self.palette[game.next_piece])
        for i, label in enumerate(("SCORE", "LEVEL", "LINES")):
            y = 102 + i * 54
            self.text(label, x, y, self.muted)
            self.text(self.values[i], x, y + 16, self.text_color)
        self.text("MENU", x, 270, self.accent)
        self.text("Pause", x, 286, self.muted)

    def overlay(self, game):
        center = self.width // 2
        self.rect(12, 90, self.width - 24, 140, self.border)
        self.rect(14, 92, self.width - 28, 136, self.background)
        if game.state == TITLE:
            self.text("BRICK BY BRICK", center, 108, self.accent, large=True, center=True)
            self.text("Switches move", center, 143, self.muted, center=True)
            self.text("D-pad rotates/drops", center, 166, self.muted, center=True)
            self.text("SELECT  /  Start", center, 197, self.text_color, center=True)
            return
        if game.state == PAUSED:
            heading, detail, prompt = "PAUSED", "MENU  /  Resume", "BACK  /  Restart"
        else:
            heading, detail, prompt = "GAME OVER", self.final_score, "SELECT  /  Restart"
        self.text(heading, center, 112, self.accent, large=True, center=True)
        self.text(detail, center, 154, self.muted, center=True)
        self.text(prompt, center, 192, self.text_color, center=True)

    def draw(self, game):
        self.rect(0, 0, self.width, self.height, self.background)
        self.field(game)
        self.panel(game)
        if game.state in (TITLE, PAUSED, OVER):
            self.overlay(game)
