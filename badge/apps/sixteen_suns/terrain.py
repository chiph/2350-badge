import math
import random

import sprites

GROUND_Y = 210
TOP = 108
SLAB = 4
HEIGHT = GROUND_Y - TOP

COLUMN = 2
PER_TILE = 16
TILE_W = COLUMN * PER_TILE
TILES = 12
COLUMNS = TILES * PER_TILE

TAPER = 44
SIGN_W = 56
CENTRE = 60
TUNNEL_SPACING = 192

# length, guaranteed clear gap, sway of the centre line, sway period
TUNNELS = (
    (640, 46, 3, 400),
    (980, 38, 11, 330),
    (1500, 31, 17, 290),
)


class Tunnel:
    def __init__(self, start, kind):
        self.start = start
        self.kind = kind
        self.length, self.gap, self.sway, self.period = TUNNELS[kind]
        self.end = start + self.length
        self.available = True
        self.entered = False
        self.fuelled = False

    def centre(self, along):
        middle = self.length / 2
        ease = min(1, along / 130, (self.length - along) / 130)
        return CENTRE + self.sway * ease * math.cos((along - middle) * 2 * math.pi / self.period)

    def in_sign(self, along):
        return abs(along - self.length / 2) <= SIGN_W / 2

    def sign_y(self):
        return TOP + self.centre(self.length / 2) - self.gap / 2


class Terrain:
    def __init__(self, pens):
        self.tiles = [image(TILE_W, HEIGHT) for _ in range(TILES)]
        self.floor = bytearray(COLUMNS)
        self.ceiling = bytearray(COLUMNS)
        self.reset(pens)

    def reset(self, pens):
        self.pens = pens
        self.camera = 0.0
        self.tunnels = ()
        self.level = 12
        self.goal = 20
        self.slope = 1
        self.jag = 2
        self.next_tile = 0
        self.fill()

    def fill(self):
        while self.next_tile * TILE_W < self.camera + screen.width + TILE_W:
            self.build(self.next_tile)
            self.next_tile += 1

    def scroll(self, distance):
        self.camera += distance
        self.fill()
        if self.tunnels and self.tunnels[-1].end < self.camera - 40:
            self.tunnels = ()

    def recolour(self, pens):
        self.pens = pens
        for number in range(self.next_tile - TILES, self.next_tile):
            if number >= 0:
                self.paint(number)

    def add_tunnels(self, kind):
        first = Tunnel(self.next_tile * TILE_W + 128, kind)
        self.tunnels = (first, Tunnel(first.end + TUNNEL_SPACING, kind))

    def close_tunnels(self, keep=None):
        for tunnel in self.tunnels:
            if tunnel is not keep:
                tunnel.available = False

    def tunnel_near(self):
        for tunnel in self.tunnels:
            if tunnel.available and tunnel.start - self.camera < screen.width + 50 and tunnel.end > self.camera:
                return True
        return False

    def ridge(self):
        if abs(self.level - self.goal) <= self.slope:
            self.goal = random.randint(26, 42) if random.random() < 0.12 else random.randint(4, 20)
            self.slope = random.randint(1, 3)
        elif self.level < self.goal:
            self.level += self.slope
        else:
            self.level -= self.slope
        return self.level

    def build(self, number):
        first = number * PER_TILE
        tile_x = first * COLUMN
        for tunnel in self.tunnels:
            if tile_x + TILE_W > tunnel.start - 100 and tile_x < tunnel.end + 40:
                break
        else:
            tunnel = None
        for column in range(first, first + PER_TILE):
            slot = column % COLUMNS
            x = column * COLUMN
            level = self.ridge()
            ceiling = 0
            floor = HEIGHT - level
            if tunnel and tunnel.start - 100 < x < tunnel.end + 40:
                self.goal = 6
                self.slope = 1
                along = x - tunnel.start
                if 0 <= along <= tunnel.length:
                    self.jag = max(0, min(7, self.jag + random.randint(-2, 2)))
                    signed = tunnel.in_sign(along)
                    jag = 0 if signed else self.jag
                    centre = tunnel.centre(tunnel.length / 2 if signed else along)
                    blend = min(1, along / TAPER, (tunnel.length - along) / TAPER)
                    roof = centre - tunnel.gap / 2 - jag
                    bed = min(HEIGHT - 3, centre + tunnel.gap / 2 + (0 if signed else 7 - jag))
                    ceiling = int(SLAB + 2 + (roof - SLAB - 2) * blend)
                    floor = int(floor + (bed - floor) * blend)
            self.floor[slot] = floor
            self.ceiling[slot] = ceiling
        self.paint(number)

    def paint(self, number):
        tile = self.tiles[number % TILES]
        sprites.erase(tile)
        base = (number % TILES) * PER_TILE
        ground, shade = self.pens
        tile.pen = ground
        for index in range(PER_TILE):
            floor = self.floor[base + index]
            tile.rectangle(index * COLUMN, floor, COLUMN, HEIGHT - floor)
            ceiling = self.ceiling[base + index]
            if ceiling:
                tile.rectangle(index * COLUMN, SLAB, COLUMN, ceiling - SLAB)
        tile.pen = shade
        for index in range(0, PER_TILE, 2):
            floor = self.floor[base + index]
            depth = HEIGHT - floor
            if depth > 9 and not self.ceiling[base + index]:
                for _ in range(depth // 8):
                    tile.put(index * COLUMN + random.randint(0, 3), floor + random.randint(4, depth - 2))

    def draw(self):
        number = int(self.camera) // TILE_W
        x = -(int(self.camera) % TILE_W)
        while x < screen.width:
            screen.blit(self.tiles[number % TILES], vec2(x, TOP))
            number += 1
            x += TILE_W

    def hits(self, x0, y0, x1, y1):
        if y1 <= TOP:
            return False
        top = y0 - TOP
        bottom = y1 - TOP
        first = int(self.camera + x0) // COLUMN
        last = int(self.camera + x1) // COLUMN
        for column in range(first, last + 1):
            slot = column % COLUMNS
            if bottom > self.floor[slot]:
                return True
            ceiling = self.ceiling[slot]
            if ceiling and top < ceiling and bottom > SLAB:
                return True
        return False

    def beam_end(self, x, y):
        if y < TOP:
            return screen.width
        while x < screen.width:
            if self.hits(x, y, x, y + 1):
                return x
            x += COLUMN
        return screen.width

    def progress(self, x0, y0, x1, y1):
        """Return an available tunnel when the ship reaches its pump or clears its exit."""
        left = self.camera + x0
        middle = self.camera + (x0 + x1) / 2
        for tunnel in self.tunnels:
            if not tunnel.available:
                continue
            if left >= tunnel.end:
                tunnel.available = False
                if tunnel.fuelled:
                    return tunnel
                continue
            if tunnel.fuelled:
                continue
            along = middle - tunnel.start
            if along < 0:
                tunnel.entered = False
            elif along < TAPER:
                tunnel.entered = y0 >= TOP + SLAB + 2
            elif tunnel.entered and along >= tunnel.length / 2 and tunnel.in_sign(along):
                roof = tunnel.sign_y()
                if y0 >= roof and y1 <= roof + tunnel.gap:
                    return tunnel
        return None
