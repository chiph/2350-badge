"""Convert a TTF or OTF font to the badge's .af format.

install.py runs this for you with --font. To run it by itself:
    python3 -m pip install freetype-py
    python3 tools/lcars/make_font.py MyFont.ttf badge/apps/menu/lcars.af
"""

import struct
import sys

import freetype

CHARACTERS = [chr(code) for code in range(32, 127)] + ["\u00b0"]
CURVE_STEPS = 5
# the screen is laid out for capitals this tall, out of the format's limit of 127
CAPITAL_HEIGHT = 96
# used when a font file holds a range of weights
WEIGHT = 700


def flatten(outline):
    """Return each contour as a list of points, with its curves cut into short lines."""
    contours = []

    def start(point, _):
        contours.append([(point.x, point.y)])

    def line(point, _):
        contours[-1].append((point.x, point.y))

    def curve(*controls):
        points = [contours[-1][-1]] + [(point.x, point.y) for point in controls]
        for step in range(1, CURVE_STEPS + 1):
            t = step / CURVE_STEPS
            level = points
            while len(level) > 1:
                level = [((1 - t) * a[0] + t * b[0], (1 - t) * a[1] + t * b[1]) for a, b in zip(level, level[1:])]
            contours[-1].append(level[0])

    outline.decompose(
        None,
        move_to=start,
        line_to=line,
        conic_to=lambda a, b, _: curve(a, b),
        cubic_to=lambda a, b, c, _: curve(a, b, c),
    )
    return contours


def tidy(contour):
    """Drop repeated points left behind by rounding."""
    points = [point for index, point in enumerate(contour) if index == 0 or point != contour[index - 1]]
    if len(points) > 1 and points[0] == points[-1]:
        points.pop()
    return points


def set_weight(face):
    """Pick a weight from a variable font; other fonts have only one."""
    try:
        axes = face.get_variation_info().axes
    except freetype.FT_Exception:
        return
    if any(axis.tag == "wght" for axis in axes):
        face.set_var_design_coords(
            [max(axis.minimum, min(axis.maximum, WEIGHT)) if axis.tag == "wght" else axis.default for axis in axes]
        )


def convert(source):
    face = freetype.Face(source)
    set_weight(face)
    loaded = []
    for character in CHARACTERS:
        if not face.get_char_index(character):
            print("missing from font:", repr(character))
            continue
        face.load_char(character, freetype.FT_LOAD_NO_SCALE | freetype.FT_LOAD_NO_BITMAP)
        loaded.append((ord(character), face.glyph.advance.x, flatten(face.glyph.outline)))

    every = [value for _, _, contours in loaded for contour in contours for point in contour for value in point]
    scale = 127 / max(abs(value) for value in every)
    capital = [y for code, _, contours in loaded if code == ord("H") for contour in contours for _, y in contour]
    if capital:
        scale = min(scale, CAPITAL_HEIGHT / max(capital))

    glyphs, paths, points = b"", [], b""
    for code, advance, contours in loaded:
        contours = [tidy([(round(x * scale), round(-y * scale)) for x, y in contour]) for contour in contours]
        contours = [contour for contour in contours if len(contour) > 2]
        xs = [x for contour in contours for x, _ in contour] or [0]
        ys = [y for contour in contours for _, y in contour] or [0]
        # the box is measured upwards from the baseline, but the points run downwards
        glyphs += struct.pack(
            ">HbbBBBB", code, min(xs), -max(ys), max(xs) - min(xs), max(ys) - min(ys), round(advance * scale), len(contours)
        )
        for contour in contours:
            paths.append(len(contour))
            points += b"".join(struct.pack(">bb", x, y) for x, y in contour)

    wide = max(paths) > 255
    header = b"af!?" + struct.pack(">HHHH", int(wide), len(loaded), len(paths), len(points) // 2)
    return header + glyphs + struct.pack(">%d%s" % (len(paths), "H" if wide else "B"), *paths) + points


if __name__ == "__main__":
    data = convert(sys.argv[1])
    with open(sys.argv[2], "wb") as f:
        f.write(data)
    print("wrote", sys.argv[2], len(data), "bytes")
