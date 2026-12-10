"""Pick a visualizer colour from a cover image.

The most *characteristic* colour wins: cover colours are bucketed, each bucket is scored by
how many pixels it has times how saturated it is, so a small vivid sunset beats a big grey sky.
The result is pushed to a fixed vividness so it always reads on the dark wallpaper; grey or
missing covers fall back to the default violet.
"""
import colorsys
import io

from npdata import DEFAULT_TINT


def _rgb(h, s, v) -> str:
    r, g, b = colorsys.hsv_to_rgb(h, s, v)
    return f"{round(r * 255)},{round(g * 255)},{round(b * 255)}"


def tint_from_pixels(pixels):
    """(low, high) "R,G,B" strings from an iterable of (r, g, b) 0-255 tuples."""
    buckets = {}
    for r, g, b in pixels:
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        if s < 0.25 or v < 0.2:          # greys, near-black: no character
            continue
        key = int(h * 24) % 24           # 15-degree hue buckets
        n, hs, ss = buckets.get(key, (0, 0.0, 0.0))
        buckets[key] = (n + 1, hs + h, ss + s)
    if not buckets:
        return DEFAULT_TINT
    n, hs, ss = max(buckets.values(), key=lambda b: b[0] * (b[2] / b[0]))
    if n < 12:                           # a few stray pixels aren't the cover's colour
        return DEFAULT_TINT
    h = hs / n
    s = min(0.85, max(0.5, ss / n))
    return _rgb(h, s, 0.85), _rgb(h, s * 0.45, 0.98)


def tint_from_image_bytes(data):
    """(low, high) from encoded image bytes; DEFAULT_TINT if Pillow can't read it."""
    try:
        from PIL import Image
        with Image.open(io.BytesIO(data)) as im:
            im = im.convert("RGB")
            im.thumbnail((48, 48))
            return tint_from_pixels(im.getdata())
    except Exception:
        return DEFAULT_TINT
