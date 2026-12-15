"""Draws assets/et-player.png and assets/et-player.ico. Needs Pillow (pip install Pillow); only used to make the icon.

The logo is East Turkistan's flag, the Kok Bayraq: a white half moon on sky blue, with a play button where the
flag's star is. Glossy style: a bright blue tile with a shine across the top, and a softly lit, slightly shadowed
half moon and play button."""
import math
import shutil
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
S = 1024                         # drawn large, then shrunk, for smooth edges

TILE = [(0.0, (90, 210, 255)), (0.5, (0, 150, 255)), (1.0, (0, 90, 215))]        # light sky blue to deep blue
SYMBOL = [(0.0, (255, 255, 255)), (0.6, (236, 247, 255)), (1.0, (200, 228, 255))]  # white, a touch of blue
SHADOW = (0, 40, 120)

# Where things go, as parts of the icon's width.
MOON_OUTER = (0.46, 0.5, 0.33)       # centre x, centre y, radius
MOON_CUT = (0.555, 0.5, 0.275)       # the circle cut out of it, which makes the half moon
PLAY = (0.575, 0.5, 0.28, 0.025)     # centre x, centre y, height, corner radius


def gradient(stops, angle):
    """A linear gradient through (position, colour) stops; the angle in degrees sets its direction."""
    a = math.radians(angle)
    dx, dy = math.cos(a - math.pi / 2), math.sin(a - math.pi / 2)
    size = 256
    img = Image.new("RGB", (size, size))
    px = img.load()
    for y in range(size):
        for x in range(size):
            t = ((x / (size - 1) - 0.5) * -dy + (y / (size - 1) - 0.5) * dx) / (abs(dx) + abs(dy)) + 0.5
            t = min(1.0, max(0.0, t))
            for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
                if t <= p1:
                    k = (t - p0) / (p1 - p0) if p1 > p0 else 0
                    px[x, y] = tuple(round(u + (v - u) * k) for u, v in zip(c0, c1))
                    break
            else:
                px[x, y] = stops[-1][1]
    return img.resize((S, S), Image.Resampling.BICUBIC)


def disc(cx, cy, r):
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).ellipse([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S], fill=255)
    return mask


def rounded_triangle(points, radius):
    """A triangle with round corners: the triangle shrunk by `radius`, grown back with round edges."""
    (ax, ay), (bx, by), (cx, cy) = points
    a, b, c = math.dist((bx, by), (cx, cy)), math.dist((ax, ay), (cx, cy)), math.dist((ax, ay), (bx, by))
    perimeter = a + b + c
    ix, iy = (a * ax + b * bx + c * cx) / perimeter, (a * ay + b * by + c * cy) / perimeter   # incentre
    area = abs((bx - ax) * (cy - ay) - (cx - ax) * (by - ay)) / 2
    k = (2 * area / perimeter - radius) / (2 * area / perimeter)
    inner = [(ix + (x - ix) * k, iy + (y - iy) * k) for x, y in points]
    mask = Image.new("L", (S, S), 0)
    draw = ImageDraw.Draw(mask)
    draw.polygon(inner, fill=255)
    for i in range(3):
        draw.line([inner[i], inner[(i + 1) % 3]], fill=255, width=round(2 * radius))
    for x, y in inner:
        draw.ellipse([x - radius, y - radius, x + radius, y + radius], fill=255)
    return mask


def play_mask():
    cx, cy, height, corner = PLAY
    width = height * 0.9
    # the triangle's centre of mass sits on (cx, cy), so it looks centred
    points = [(cx - width / 3, cy - height / 2), (cx + 2 * width / 3, cy), (cx - width / 3, cy + height / 2)]
    return rounded_triangle([(x * S, y * S) for x, y in points], corner * S)


def shadow(mask, offset=0.025, blur=0.03, strength=0.45):
    soft = mask.filter(ImageFilter.GaussianBlur(blur * S))
    return ImageChops.offset(soft, 0, round(offset * S)).point(lambda v: round(v * strength))


def shine(alpha=0.20):
    """The gloss: a wide oval of light over the top of the tile, fading out downwards."""
    oval = Image.new("L", (S, S), 0)
    ImageDraw.Draw(oval).ellipse([-0.3 * S, (0.02 - 0.5) * S, 1.3 * S, (0.02 + 0.5) * S], fill=255)
    fall = Image.linear_gradient("L").resize((S, S)).point(lambda v: 255 - v)
    return ImageChops.multiply(oval, fall).point(lambda v: round(v * alpha))


def make():
    tile = Image.new("L", (S, S), 0)
    ImageDraw.Draw(tile).rounded_rectangle([0, 0, S - 1, S - 1], radius=round(S * 0.225), fill=255)
    symbol = ImageChops.lighter(ImageChops.subtract(disc(*MOON_OUTER), disc(*MOON_CUT)), play_mask())

    icon = gradient(TILE, 180)
    icon.paste(Image.new("RGB", (S, S), SHADOW), (0, 0), shadow(symbol))
    icon.paste(gradient(SYMBOL, 180), (0, 0), symbol)
    icon.paste(Image.new("RGB", (S, S), (255, 255, 255)), (0, 0), shine())
    icon = icon.convert("RGBA")
    icon.putalpha(tile)
    return icon


if __name__ == "__main__":
    big = make()
    assets = ROOT / "assets"
    assets.mkdir(exist_ok=True)
    big.resize((256, 256), Image.Resampling.LANCZOS).save(assets / "et-player.png")
    big.save(assets / "et-player.ico", sizes=[(s, s) for s in (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)])
    # The same icon under its old name: an ET Player from before 1.2.1's update builds T-Player.exe from it.
    shutil.copyfile(assets / "et-player.ico", assets / "t-player.ico")
    print("wrote", assets / "et-player.png", "and", assets / "et-player.ico")
