"""One page with everything from the chosen dashboards, without scrolling."""
from PIL import Image

from . import cards, logic
from .canvas import Canvas

WIDTH, HEIGHT, GAP = 1350, 866, 10  # the panel on the home screen
VALVE_COLUMNS = 2


class Page:
    def __init__(self, configs, width=WIDTH, height=HEIGHT, zoom=1.0):
        self.width, self.height, self.zoom = width, height, zoom
        self.found = logic.collect(configs)
        self.places = []  # [(card, x, y, w, h)]
        self._place()
        self.cards = [p[0] for p in self.places]
        self.keys = {}
        self.image = Image.new("RGBA", (int(round(width * zoom)), int(round(height * zoom))), (0, 0, 0, 0))

    def _place(self):
        f = self.found
        bands = []  # [(natural height, function(y, height))]
        if f["weather"]:
            bands.append((270, lambda y, h: self._row(y, h, [
                (cards.Now(f["weather"]), 0.215), (cards.Hourly(f["weather"]), 0.45), (cards.Daily(f["weather"]), 0.335)])))
        row = [cards.Pump(c) for c in f["pumps"]] + ([cards.Valves(f["valves"])] if f["valves"] else [])
        row += [cards.Chart(c) for c in f["charts"]]
        if f["batteries"] or f["tiles"]:
            row.append(cards.Status({"batteries": f["batteries"], "tiles": f["tiles"]}))
        for i in range(0, len(row), 4):
            bands.append((158, lambda y, h, part=row[i:i + 4]: self._row(y, h, [(c, 1) for c in part])))
        if f["floors"]:
            lines = max(-(-len(x["valves"]) // VALVE_COLUMNS) for x in f["floors"])
            charts = 160 if any(x["charts"] for x in f["floors"]) else 0
            bands.append((34 + charts + lines * 78, lambda y, h: self._floors(y, h, lines, bool(charts))))
        if f["lights"]:
            bands.append((74, lambda y, h: self._row(y, h, [(cards.Lights(f["lights"]), 1)])))
        natural, y = sum(b[0] for b in bands), 0.0
        room = self.height - GAP * (len(bands) - 1)
        scale = min(1.2, room / float(natural)) if bands else 1
        for size, place in bands:
            place(y, size * scale)
            y += size * scale + GAP

    def _row(self, y, h, parts, x=0.0, width=None):
        width = self.width if width is None else width
        unit = (width - GAP * (len(parts) - 1)) / float(sum(p[1] for p in parts))
        for card, part in parts:
            self.places.append((card, x, y, part * unit, h))
            x += part * unit + GAP

    def _floors(self, y, h, lines, charts):
        floors = self.found["floors"]
        w = (self.width - 2 * GAP * (len(floors) - 1)) / float(len(floors))
        tile = 68 * h / (34 + (160 if charts else 0) + lines * 78.0)
        for i, floor in enumerate(floors):
            x = i * (w + 2 * GAP)
            self.places.append((cards.Heading(floor), x, y, w, 30))
            top = y + 34
            chart_h = h - 34 - lines * (tile + GAP)
            if floor["charts"]:
                self._row(top, chart_h, [(cards.Chart(c), 1) for c in floor["charts"]], x, w)
            if charts:
                top += chart_h + GAP
            tw = (w - GAP * (VALVE_COLUMNS - 1)) / VALVE_COLUMNS
            for n, valve in enumerate(floor["valves"]):
                self.places.append((cards.Thermostat(valve), x + n % VALVE_COLUMNS * (tw + GAP),
                                    top + n // VALVE_COLUMNS * (tile + GAP), tw, tile))

    def changed(self, data):
        """Cards whose content differs from the last picture: [(place, view, key)]."""
        out = []
        for i, place in enumerate(self.places):
            view = place[0].view(data)
            k = cards.key(view)
            if self.keys.get(i) != k:
                out.append((i, view, k))
        return out

    def draw(self, changed):
        """Draws the changed cards into self.image."""
        for i, view, k in changed:
            card, x, y, w, h = self.places[i]
            cv = Canvas(w, h, self.zoom)
            card.draw(cv, view)
            picture = cv.result()
            at = int(round(x * self.zoom)), int(round(y * self.zoom))
            self.image.paste(picture, at)
            self.keys[i] = k
        return self.image
