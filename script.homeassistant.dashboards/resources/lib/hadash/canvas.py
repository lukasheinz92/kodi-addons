"""Drawing on a transparent picture in the colours and the font of the Kodi skin. Shapes and texts are drawn twice as big
and scaled down (smooth edges)."""
import json
import math
import os

from PIL import Image, ImageChops, ImageDraw, ImageFont

from . import logic

SS = 2
MIN_FONT = 17  # smaller texts are unreadable from a sofa


class Theme:
    """Colours of the skin; the defaults are those of Estuary."""
    fg, muted, dark = (240, 240, 240), (160, 160, 160), (26, 33, 35)
    accent, selected = (77, 195, 224), (255, 129, 0)
    red, blue = (240, 98, 82), (122, 202, 254)
    panel, panel_alpha = (0, 0, 0), 0.55


def _lighter(rgb, target=135):
    """The colour with enough light for a text on a dark card."""
    light = 0.3 * rgb[0] + 0.59 * rgb[1] + 0.11 * rgb[2]
    f = max(0.0, (target - light) / (255 - light))
    return tuple(int(c + (255 - c) * f) for c in rgb)


def set_theme(colors):
    """colors: names of the skin → "AARRGGBB". """
    rgb = {k: tuple(int(v[i:i + 2], 16) for i in (2, 4, 6)) for k, v in colors.items() if len(v) == 8}
    Theme.fg, Theme.muted = rgb.get("white", Theme.fg), rgb.get("grey", Theme.muted)
    if "button_focus" in rgb:
        Theme.accent = _lighter(rgb["button_focus"])
    r, g, b = rgb.get("selected", (0, 0, 0))
    if r > g > b:  # some themes have a green or blue one, that would not mean warm
        Theme.selected = _lighter((r, g, b))
    r, g, b = Theme.accent
    logic.set_scale(Theme.accent if max(g, b) > r else logic.COLD, Theme.selected)


def set_fonts(regular, bold):
    """Font files of the skin; without them Roboto is used."""
    FILES.update({w: p for w, p in ((400, regular), (500, regular), (600, bold), (700, bold)) if p and os.path.isfile(p)})
    FILES["bold"] = bool(bold and os.path.isfile(bold)) or not regular
    if not FILES["bold"]:
        FILES.update({600: regular, 700: regular})
    _fonts.clear()


FILES = {"bold": True}  # False: the skin has no bold file, bold texts are drawn twice
_fonts, _icons, FONT_DIR = {}, {}, os.path.join(os.path.dirname(__file__), "..", "..", "fonts")


def font(size, weight):
    key = (round(size), weight)
    if key not in _fonts:
        name = "mdi.ttf" if weight == "mdi" else "Roboto-%d.ttf" % weight
        _fonts[key] = ImageFont.truetype(FILES.get(weight) or os.path.join(FONT_DIR, name), key[0])
    return _fonts[key]


def length(f, text):
    return f.getlength(text) if hasattr(f, "getlength") else f.getsize(text)[0]


def write(d, x, y, text, f, color, middle=False):
    """Text with its base line at y, or centred on (x, y). Without `anchor`, which old Pillow doesn't know."""
    ascent, descent = f.getmetrics()
    if middle:
        x, y = x - length(f, text) / 2, y - (ascent + descent) / 2
    else:
        y -= ascent
    d.text((int(round(x)), int(round(y))), text, font=f, fill=color)


def rounded(d, w, h, r):
    """White rounded rectangle over the whole mask. Kodi for Windows has Pillow 6, without rounded_rectangle."""
    if hasattr(d, "rounded_rectangle"):
        d.rounded_rectangle((0, 0, w - 1, h - 1), r, fill=255)
        return
    r = int(min(r, (w - 1) // 2, (h - 1) // 2))
    d.rectangle((r, 0, w - 1 - r, h - 1), fill=255)
    d.rectangle((0, r, w - 1, h - 1 - r), fill=255)
    for x in (0, w - 1 - 2 * r):
        for y in (0, h - 1 - 2 * r):
            d.ellipse((x, y, x + 2 * r, y + 2 * r), fill=255)


def glyph(name):
    if not _icons:
        with open(os.path.join(FONT_DIR, "mdi.json"), encoding="utf-8") as f:
            _icons.update(json.load(f))
    return chr(_icons.get((name or "").replace("mdi:", ""), _icons["help-circle-outline"]))


class Canvas:
    def __init__(self, w, h, z=1.0):
        self.w, self.h, self.k = w, h, z * SS
        self.size = int(round(w * z)), int(round(h * z))
        # Premultiplied colours: pasting through a mask is then exactly "draw over", also in the transparent parts.
        self.img = Image.new("RGBA", (self.size[0] * SS, self.size[1] * SS), (0, 0, 0, 0))

    def result(self):
        small = self.img.resize(self.size, Image.BOX)
        return Image.frombytes("RGBa", small.size, small.tobytes()).convert("RGBA")

    def _box(self, x, y, w, h):
        k = self.k
        return int(round(x * k)), int(round(y * k)), int(round((x + w) * k)), int(round((y + h) * k))

    def _paint(self, color, box, mask, alpha):
        if alpha < 1:
            mask = mask.point(lambda v: int(v * alpha + 0.5))
        self.img.paste(tuple(color) + (255,), box, mask)

    def _shape(self, box, r):
        w, h = max(1, box[2] - box[0]), max(1, box[3] - box[1])
        mask = Image.new("L", (w, h), 0)
        rounded(ImageDraw.Draw(mask), w, h, min(r * self.k, w / 2, h / 2))
        return mask

    def rrect(self, x, y, w, h, r, color, alpha=1.0):
        box = self._box(x, y, w, h)
        mask = self._shape(box, r)
        self._paint(color, box[:2] + (box[0] + mask.width, box[1] + mask.height), mask, alpha)

    def gradient(self, x, y, w, h, r, left, right):
        """Rounded rectangle with a horizontal gradient."""
        box = self._box(x, y, w, h)
        mask = self._shape(box, r)
        strip = Image.new("RGB", (2, 1))
        strip.putdata([left, right])
        fill = strip.resize(mask.size, Image.BILINEAR, box=(0.5, 0, 1.5, 1))
        self.img.paste(fill.convert("RGBA"), box[:2], mask)

    def circle(self, cx, cy, r, color, alpha=1.0):
        self.rrect(cx - r, cy - r, 2 * r, 2 * r, r, color, alpha)

    def line(self, points, width, color, alpha=1.0, dash=None):
        """Polyline with round ends and joints. dash = length of dashes and gaps."""
        k, r = self.k, width / 2
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        x0, y0 = min(xs) - width, min(ys) - width
        box = self._box(x0, y0, max(xs) + width - x0, max(ys) + width - y0)
        mask = Image.new("L", (box[2] - box[0] + 1, box[3] - box[1] + 1), 0)
        d = ImageDraw.Draw(mask)
        for seg in _dashes(points, dash) if dash else [points]:
            pts = [((x * k) - box[0], (y * k) - box[1]) for x, y in seg]
            d.line(pts, fill=255, width=max(1, int(round(width * k))))
            for x, y in pts:
                d.ellipse((x - r * k, y - r * k, x + r * k, y + r * k), fill=255)
        self._paint(color, box[:2] + (box[0] + mask.width, box[1] + mask.height), mask, alpha)

    def curve(self, points, width, color_at, base, area_alpha, area_alpha_end=0.0):
        """Chart line and the fading area below it down to `base`; color_at(y) → colour at that height."""
        k = self.k
        x0, x1 = points[0][0], points[-1][0]
        y0 = min(p[1] for p in points) - width
        box = self._box(x0 - width, y0, x1 - x0 + 2 * width, base - y0)
        w, h = box[2] - box[0], box[3] - box[1]
        fill = Image.new("RGB", (1, h))
        fill.putdata([color_at((box[1] + i) / k) for i in range(h)])
        fill = fill.resize((w, h)).convert("RGBA")
        pts = [(x * k - box[0], y * k - box[1]) for x, y in points]
        area = Image.new("L", (w, h), 0)
        ImageDraw.Draw(area).polygon(pts + [(pts[-1][0], h), (pts[0][0], h)], fill=255)
        fade = Image.new("L", (1, h))
        fade.putdata([int(255 * (area_alpha + (area_alpha_end - area_alpha) * i / h)) for i in range(h)])
        self.img.paste(fill, box[:2], ImageChops.multiply(area, fade.resize((w, h))))
        stroke, r = Image.new("L", (w, h), 0), width * k / 2
        d = ImageDraw.Draw(stroke)
        d.line(pts, fill=255, width=int(round(width * k)), joint="curve")
        for x, y in (pts[0], pts[-1]):
            d.ellipse((x - r, y - r, x + r, y + r), fill=255)
        self.img.paste(fill, box[:2], stroke)

    # ---- text: y is the vertical middle of the line ----

    def _font(self, size, weight):
        return font(max(size, MIN_FONT) * self.k, weight)

    def text_width(self, text, size, weight=400):
        return sum(length(f, s) for s, f, _ in self._runs(text, size, weight)) / self.k

    def _runs(self, text, size, weight):
        """Roboto has no arrows: ↑ and ↓ come from the icon font."""
        out, part, plain = [], "", self._font(size, weight)
        for ch in text:
            if ch in "↑↓":
                if part:
                    out.append((part, plain, 0))
                    part = ""
                out.append((glyph("arrow-up" if ch == "↑" else "arrow-down"), self._font(size, "mdi"), 0.12))
            else:
                part += ch
        return out + ([(part, plain, 0)] if part else [])

    def text(self, x, y, text, size, color=None, weight=400, align="l", alpha=1.0, max_width=None):
        """Draws one line, returns its width."""
        if max_width is not None and self.text_width(text, size, weight) > max_width:
            while text and self.text_width(text + "…", size, weight) > max_width:
                text = text[:-1]
            text = text.rstrip() + "…"
        color = tuple(color or Theme.fg) + (255,)
        width = self.text_width(text, size, weight)
        x -= width * {"l": 0, "m": 0.5, "r": 1}[align]
        k, px = self.k, max(size, MIN_FONT)
        if alpha < 1:
            color = tuple(int(c * alpha) for c in color)
        d, base, cur = ImageDraw.Draw(self.img), (y + px * 0.355) * k, x * k
        for part, f, drop in self._runs(text, size, weight):
            write(d, cur, base + drop * px * k, part, f, color)
            if weight in (600, 700) and not FILES["bold"]:
                write(d, cur + max(1, px * k * 0.03), base + drop * px * k, part, f, color)
            cur += length(f, part)
        return width

    def icon(self, cx, cy, name, size, color, alpha=1.0):
        color = tuple(int(c * alpha) for c in tuple(color) + (255,))
        write(ImageDraw.Draw(self.img), cx * self.k, cy * self.k, glyph(name), font(size * self.k, "mdi"), color, True)

    def card(self, x, y, w, h):
        self.rrect(x, y, w, h, 6, Theme.panel, Theme.panel_alpha)


def _dashes(points, length):
    out, seg, left, on = [], [points[0]], length, True
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        dist, done = math.hypot(x1 - x0, y1 - y0), 0.0
        while dist - done > left:
            done += left
            p = (x0 + (x1 - x0) * done / dist, y0 + (y1 - y0) * done / dist)
            if on:
                out.append(seg + [p])
            seg, on, left = [p], not on, length
        left -= dist - done
        seg.append((x1, y1))
    return out + ([seg] if on and len(seg) > 1 else [])


# ---- weather icons of sky-seer (64×64 grid) ----

SUN, MOON, CLOUD, DARK = (245, 179, 1), (195, 205, 224), (207, 214, 225), (142, 154, 172)
DROP, SNOW, BOLT, FOG = (59, 130, 246), (124, 196, 245), (245, 196, 0), (154, 165, 181)


def weather_icon(cv, name, x, y, size):
    s = size / 64.0
    p = lambda px, py: (x + px * s, y + py * s)

    def line(x1, y1, x2, y2, width, color):
        cv.line([p(x1, y1), p(x2, y2)], width * s, color)

    def sun(cx, cy, r):
        for i in range(8):
            c, n = math.cos(i * math.pi / 4), math.sin(i * math.pi / 4)
            line(cx + c * (r + 4), cy + n * (r + 4), cx + c * (r + 9), cy + n * (r + 9), 3.2, SUN)
        cv.circle(*p(cx, cy), r * s, SUN)

    def moon(cx, cy, r):
        k, box = cv.k, cv._box(*p(cx - r, cy - r), 2 * r * s, 2 * r * s)
        mask = Image.new("L", (box[2] - box[0], box[3] - box[1]), 0)
        d, u = ImageDraw.Draw(mask), r * s * k
        d.ellipse((0, 0, mask.width - 1, mask.height - 1), fill=255)
        d.ellipse(((1 + 1.16 - 0.89) * u, (1 - 0.575 - 0.89) * u, (1 + 1.16 + 0.89) * u, (1 - 0.575 + 0.89) * u), fill=0)
        cv.img.paste(MOON + (255,), box, mask)

    def cloud(cx, cy, q=1.0, color=CLOUD):
        for dx, dy, r in ((11, -11, 11), (24, -19, 14), (36, -11, 11)):
            cv.circle(*p(cx + dx * q, cy + dy * q), r * q * s, color)
        cv.rrect(*p(cx + 11 * q, cy - 14 * q), 25 * q * s, 14 * q * s, 0, color)

    def drops(n, x0, y0, length=9):
        for i in range(n):
            line(x0 + i * 10, y0, x0 + i * 10 - 3, y0 + length, 3.2, DROP)

    def flake(cx, cy, r=4.5):
        for i in range(3):
            dx, dy = math.cos(i * math.pi / 3) * r, math.sin(i * math.pi / 3) * r
            line(cx - dx, cy - dy, cx + dx, cy + dy, 2.4, SNOW)

    base = name.rsplit("-", 1)[0]
    if name == "clear-day":
        sun(32, 32, 12)
    elif name == "clear-night":
        moon(30, 32, 16)
    elif base == "partly":
        sun(23, 23, 9) if name.endswith("day") else moon(24, 22, 11)
        cloud(14, 52, 0.95)
    elif base == "showers":
        moon(42, 20, 10) if name.endswith("night") else sun(42, 20, 8)
        cloud(8, 42, 0.95)
        drops(3, 18, 48)
    elif name == "cloudy":
        cloud(20, 46, 0.75, DARK)
        cloud(8, 54)
    elif name == "fog":
        cloud(10, 38)
        for x1, y1, x2 in ((10, 46, 54), (16, 53, 48), (12, 60, 40)):
            line(x1, y1, x2, y1, 3.2, FOG)
    elif name == "drizzle":
        cloud(10, 40)
        for i in range(4):
            cv.circle(*p(18 + i * 10, 48 + (i % 2) * 5), 2.2 * s, DROP)
    elif name == "rain":
        cloud(10, 40, 1, DARK)
        drops(4, 19, 46)
    elif name == "sleet":
        cloud(10, 40, 1, DARK)
        drops(2, 19, 46)
        flake(26, 54)
        flake(46, 52)
    elif name == "snow":
        cloud(10, 40)
        for cx, cy in ((20, 50), (32, 56), (44, 50)):
            flake(cx, cy)
    elif name == "storm":
        cloud(10, 38, 1, DARK)
        k = cv.k
        shape = [(33, 42), (26, 42), (31, 32), (29, 32), (22, 47), (28, 47), (24, 59), (36, 42)]
        ImageDraw.Draw(cv.img).polygon([(px * k, py * k) for px, py in (p(*q) for q in shape)], fill=BOLT + (255,))
        drops(2, 18, 46, 7)
        drops(1, 46, 46, 7)
    else:
        cloud(10, 46)
        cv.text(*p(32, 32), "?", 18 * s, DARK, 700, "m")
