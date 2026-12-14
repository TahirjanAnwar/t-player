"""Draws assets/t-player.png and assets/t-player.ico. Needs Pillow (pip install Pillow); only used to make the icon.

The logo is East Turkistan's flag, the Kok Bayraq: a white crescent on sky blue, with a play button where the
flag's star is."""
import math
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SIZE = 1024                      # drawn large, then shrunk, for smooth edges
BLUE = (0, 153, 255)             # the Kok Bayraq's sky blue (#0099FF)
WHITE = (255, 255, 255, 255)

# Where things go, as parts of the icon's width. The crescent opens to the right, like the flag's.
SHIFT = 0.045                    # the whole symbol, nudged right so crescent and play button sit centred together
CRESCENT = {"outer": (0.385 + SHIFT, 0.5, 0.300),   # centre x, centre y, radius
            "inner": (0.470 + SHIFT, 0.5, 0.250)}   # the circle cut out of it
PLAY = {"cx": 0.655 + SHIFT, "cy": 0.5, "height": 0.30, "corner": 0.03}


def circle_mask(size, cx, cy, r):
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse([(cx - r) * size, (cy - r) * size, (cx + r) * size, (cy + r) * size], fill=255)
    return mask


def crescent_mask(size):
    return ImageChops.subtract(circle_mask(size, *CRESCENT["outer"]), circle_mask(size, *CRESCENT["inner"]))


def rounded_triangle_mask(size, points, radius):
    """A triangle with round corners: the triangle shrunk by `radius`, grown back with round edges."""
    (ax, ay), (bx, by), (cx, cy) = points
    a, b, c = math.dist((bx, by), (cx, cy)), math.dist((ax, ay), (cx, cy)), math.dist((ax, ay), (bx, by))
    perimeter = a + b + c
    ix, iy = (a * ax + b * bx + c * cx) / perimeter, (a * ay + b * by + c * cy) / perimeter   # incentre
    area = abs((bx - ax) * (cy - ay) - (cx - ax) * (by - ay)) / 2
    inradius = 2 * area / perimeter
    k = (inradius - radius) / inradius
    inner = [(ix + (x - ix) * k, iy + (y - iy) * k) for x, y in points]
    mask = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(mask)
    draw.polygon(inner, fill=255)
    for i in range(3):
        draw.line([inner[i], inner[(i + 1) % 3]], fill=255, width=round(2 * radius))
    for x, y in inner:
        draw.ellipse([x - radius, y - radius, x + radius, y + radius], fill=255)
    return mask


def play_mask(size):
    height = PLAY["height"] * size
    width = height * 0.9
    cx, cy = PLAY["cx"] * size, PLAY["cy"] * size
    # the triangle's centre of mass sits on (cx, cy), so it looks centred
    left, right = cx - width / 3, cx + 2 * width / 3
    points = [(left, cy - height / 2), (right, cy), (left, cy + height / 2)]
    return rounded_triangle_mask(size, points, PLAY["corner"] * size)


def make():
    icon = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    square = Image.new("L", (SIZE, SIZE), 0)
    ImageDraw.Draw(square).rounded_rectangle([0, 0, SIZE - 1, SIZE - 1], radius=round(SIZE * 0.225), fill=255)
    icon.paste(Image.new("RGBA", (SIZE, SIZE), BLUE + (255,)), (0, 0), square)
    symbol = ImageChops.lighter(crescent_mask(SIZE), play_mask(SIZE))
    icon.paste(Image.new("RGBA", (SIZE, SIZE), WHITE), (0, 0), symbol)
    return icon


if __name__ == "__main__":
    big = make()
    assets = ROOT / "assets"
    assets.mkdir(exist_ok=True)
    big.resize((256, 256), Image.Resampling.LANCZOS).save(assets / "t-player.png")
    big.save(assets / "t-player.ico", sizes=[(s, s) for s in (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)])
    print("wrote", assets / "t-player.png", "and", assets / "t-player.ico")
