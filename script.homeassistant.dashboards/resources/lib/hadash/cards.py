"""The parts of the page. What they show follows home-assistant/www/topeni-card.js and the sky-seer widgets, the colours
and the font are those of the Kodi skin.

view(d) = everything that is shown, as plain data; the picture is drawn again only when it changes. draw(cv, v) draws it.
Sizes are pixels of the panel on the home screen (1350 × 866), the full-screen window is the same page scaled."""
import json

from . import logic
from .canvas import Theme, weather_icon
from .logic import fmt, number

LOST = ("unavailable", "unknown")
SMALL, TEXT, TITLE = 18, 20, 22
GREY = (127, 127, 127)


class Data:
    """What the cards read: states, registries, history and forecasts. Filled by the connection."""

    def __init__(self):
        self.states, self.areas, self.entities, self.devices = {}, {}, {}, {}
        self.history, self.forecast = {}, {}
        self.zone, self.now = None, 0.0

    def state(self, entity):
        return self.states.get(entity) or {"s": "unavailable", "a": {}, "lc": self.now}

    def number(self, entity):
        return number(self.state(entity)["s"])

    def name(self, entity):
        return self.state(entity)["a"].get("friendly_name") or entity

    def area(self, entity):
        e = self.entities.get(entity) or {}
        return self.areas.get(e.get("ai") or (self.devices.get(e.get("di")) or {}).get("area_id")) or {}


def key(view):
    return json.dumps(view, sort_keys=True, default=str)


class Card:
    def __init__(self, config):
        self.config = config

    def history(self):
        """Entities whose history the card needs."""
        return []


class Weather(Card):
    def location(self):
        return self.config.get("location", ""), self.config.get("server")

    def forecast(self, d):
        f = d.forecast.get(self.location())
        return f, (lambda name: ((f or {}).get("current") or {}).get(name) or {})


class Now(Weather):
    def view(self, d):
        f, cur = self.forecast(d)
        if not f:
            return None
        v = lambda name: cur(name).get("v")
        old = d.now - logic.parse_iso(f["updated_at"])
        today = (f.get("daily") or [{}])[0]
        return {"sensor": ":" in (cur("temperature").get("src") or ""), "icon": f["current"].get("icon") or "unknown",
                "temp": v("temperature"), "text": f["current"].get("text") or "", "feels": v("feels_like"),
                "humidity": v("humidity"), "wind": v("wind_speed"), "hi": today.get("temp_max"), "lo": today.get("temp_min"),
                "rain": logic.nowcast(f.get("nowcast")), "stale": logic.ago(old) if f.get("stale") or old > 3 * 3600 else None}

    def draw(self, cv, v):
        w, h = cv.w, cv.h
        cv.card(0, 0, w, h)
        if not v:
            cv.text(16, 30, "Načítání…", TEXT, Theme.muted)
            return
        weather_icon(cv, v["icon"], 12, 10, 64)
        cv.text(w - 14, 42, fmt(v["temp"]) + "°", 42, Theme.fg, 700, "r")
        cv.text(16, 92, v["text"], TITLE, Theme.fg, 600, max_width=w - 32)
        rows = [("Dnes", "%s° / %s°" % (fmt(v["hi"], 0), fmt(v["lo"], 0))), ("Pocitově", fmt(v["feels"]) + "°"),
                ("Vlhkost", "–" if v["humidity"] is None else "%d %%" % round(v["humidity"])),
                ("Vítr", "–" if v["wind"] is None else "%d km/h" % round(v["wind"]))]
        step = (h - 42 - 112) / len(rows)
        for i, (label, text) in enumerate(rows):
            y = 112 + step * (i + 0.5)
            cv.text(16, y, label, TEXT, Theme.muted)
            cv.text(w - 14, y, text, TEXT, Theme.fg, 600, "r")
        rain, wet = v["rain"]
        if v["stale"]:
            cv.text(16, h - 22, "Stará data (%s)" % v["stale"], SMALL, Theme.red, max_width=w - 28)
        elif rain:
            cv.circle(21, h - 22, 5, Theme.blue if wet else GREY)
            cv.text(34, h - 22, rain if wet else "1 h bez srážek", SMALL, Theme.fg if wet else Theme.muted, max_width=w - 46)


class Hourly(Weather):
    def view(self, d):
        f, _ = self.forecast(d)
        if not f:
            return None
        hours, last, days = [], None, [x["date"] for x in f.get("daily") or []]
        for i, h in enumerate((f.get("hourly") or [])[:24]):
            t = logic.local(logic.parse_iso(h["time"]), d.zone)
            date = t.strftime("%Y-%m-%d")
            hours.append({"label": "Teď" if i == 0 else str(t.hour), "temp": h.get("temp"), "adj": h.get("temp_adj") or 0,
                          "icon": logic.icon_name(h.get("condition"), h.get("is_day", True)), "mm": h.get("precip") or 0,
                          "prob": h.get("precip_prob") or 0,
                          "day": logic.day_label(date, days.index(date) if date in days else 9) if last and date != last else None})
            last = date
        return hours

    def draw(self, cv, v):
        cv.card(0, 0, cv.w, cv.h)
        if not v:
            return
        x, w = 10, cv.w - 20
        every = -(-len(v) // max(3, int(w // 54)))
        cols = []
        for i in range(0, len(v), every):
            group = v[i:i + every]
            cols.append(dict(group[0], mm=sum(h["mm"] for h in group), prob=max(h["prob"] for h in group),
                             day=next((h["day"] for h in group if h["day"]), None)))
        temps = [t for h in cols if h["temp"] is not None for t in (h["temp"], h["temp"] - h["adj"])]
        if not temps:
            return
        col, base = w / len(cols), cv.h - 36
        top, bottom = 122, base - 26
        mid, span = (max(temps) + min(temps)) / 2, max(max(temps) - min(temps), 3)
        cx = lambda i: x + i * col + col / 2
        cy = lambda t: (top + bottom) / 2 - (t - mid) / span * (bottom - top)
        for i, h in enumerate(cols):
            if h["day"]:
                cv.line([(x + i * col, 10), (x + i * col, cv.h - 12)], 1.2, (255, 255, 255), 0.18)
                cv.text(x + i * col + 7, 15, h["day"].capitalize(), 17, Theme.accent)
        pts = [(cx(i), cy(h["temp"])) for i, h in enumerate(cols) if h["temp"] is not None]
        if len(pts) > 1:
            cv.curve(pts, 3, lambda y: Theme.selected, bottom + 10, 0.28)
        fixed = max([i for i, h in enumerate(cols) if h["adj"]] or [-1])
        raw = [(cx(i), cy(h["temp"] - h["adj"])) for i, h in enumerate(cols[:fixed + 2]) if h["temp"] is not None]
        if fixed >= 0 and len(raw) > 1:
            cv.line(raw, 1.5, Theme.muted, 0.7, 4)
        for i, h in enumerate(cols):
            px = cx(i)
            cv.text(px, 38, h["label"], SMALL, Theme.muted, 400, "m")
            weather_icon(cv, h["icon"], px - 19, 50, 38)
            if h["temp"] is not None:
                cv.text(px, cy(h["temp"]) - 17, fmt(h["temp"], 0) + "°", TEXT, Theme.fg, 600, "m")
            if h["mm"] > 0:
                bh = max(3, min(1, h["mm"] / (5.0 * every)) * 30)
                cv.rrect(px - 12, base - bh, 24, bh, 2, Theme.blue, 0.8)
            if h["prob"] >= 10:
                cv.text(px, cv.h - 20, "%d%%" % h["prob"], 17, Theme.blue, 400, "m")


class Daily(Weather):
    def view(self, d):
        f, _ = self.forecast(d)
        return f and [{"label": logic.day_label(x["date"], i), "icon": logic.icon_name(x.get("condition")), "lo": x["temp_min"],
                       "hi": x["temp_max"], "prob": x.get("precip_prob") or 0, "mm": x.get("precip") or 0}
                      for i, x in enumerate((f.get("daily") or [])[:7])
                      if x.get("temp_min") is not None and x.get("temp_max") is not None]

    def draw(self, cv, days):
        cv.card(0, 0, cv.w, cv.h)
        if not days:
            return
        lo, hi = min(r["lo"] for r in days), max(r["hi"] for r in days)
        w, span, step = cv.w, max(hi - lo, 1), (cv.h - 14) / len(days)
        bx, right = 252, w - 58
        for i, r in enumerate(days):
            y = 7 + step * (i + 0.5)
            cv.text(16, y, r["label"], TEXT)
            weather_icon(cv, r["icon"], 76, y - 17, 34)
            if r["prob"] >= 10:
                cv.text(120, y, "%d%%" % r["prob"], SMALL, Theme.blue)
            cv.text(bx - 12, y, fmt(r["lo"], 0) + "°", TEXT, Theme.muted, 400, "r")
            cv.rrect(bx, y - 4, right - bx, 8, 4, (255, 255, 255), 0.12)
            a, b = (r["lo"] - lo) / span, (r["hi"] - lo) / span
            cv.gradient(bx + a * (right - bx), y - 4, max(8, (b - a) * (right - bx)), 8, 4, Theme.accent, Theme.selected)
            cv.text(w - 14, y, fmt(r["hi"], 0) + "°", TEXT, Theme.fg, 600, "r")


class Chart(Card):
    """teplota-card"""

    def history(self):
        return [self.config["entity"]]

    def view(self, d):
        c = self.config
        cur, hours = d.number(c["entity"]), c.get("hours", 24)
        now = d.now // 300 * 300  # the curve moves every 5 minutes, not with every state change
        raw = [(t, number(s)) for t, s in d.history.get(c["entity"]) or []]
        line, pts = logic.series([p for p in raw if p[1] is not None], cur, now, hours)
        start, values, change = now - hours * 3600, [v for _, v in pts], logic.trend(pts, cur, now)
        return {"name": c.get("name") or d.name(c["entity"]), "value": cur, "average": c.get("variant") == "average",
                "scale": logic.OUTDOOR if c.get("scale") == "outdoor" else logic.ROOM,
                "humidity": d.number(c["humidity"]) if c.get("humidity") else None,
                "trend": None if change is None else round(change, 1),
                "line": [(round((t - start) / (now - start), 3), round(v, 2)) for t, v in line],
                "min": min(values) if values else None, "max": max(values) if values else None}

    def draw(self, cv, v):
        w, h = cv.w, cv.h
        cv.card(0, 0, w, h)
        color = logic.temp_color(v["value"], v["scale"])
        if v["average"]:
            cv.rrect(0, 0, w, 4, 0, Theme.accent)
        cv.text(12, 21, v["name"], SMALL, Theme.fg if v["average"] else Theme.muted, max_width=w - 20)
        x = 12 + cv.text(12, 53, fmt(v["value"]) + "°", 32, color if v["value"] is not None else Theme.muted, 700) + 6
        t = v["trend"]
        if t is not None and abs(t) > 0.15:
            cv.icon(x + 12, 53, "trending-up" if t > 0 else "trending-down", 24, Theme.selected if t > 0 else Theme.accent)
        if v["humidity"] is not None:
            tw = cv.text(w - 10, 54, "%d %%" % round(v["humidity"]), SMALL, Theme.blue, 400, "r")
            if x + 26 < w - tw - 32:
                cv.icon(w - tw - 20, 54, "water-percent", 21, Theme.blue)
        top, base = 80, h - 28
        if len(v["line"]) > 1:
            vals = [p[1] for p in v["line"]]
            lo, hi = min(vals), max(vals)
            pad = max(0.4, (hi - lo) * 0.12)
            lo, hi = lo - pad, hi + pad
            y = lambda t: top + (1 - (t - lo) / (hi - lo)) * (base - top - 4)
            pts = [(6 + p[0] * (w - 16), y(p[1])) for p in v["line"]]
            cv.curve(pts, 3, lambda py: logic.temp_color(lo + (1 - (py - top) / (base - top - 4)) * (hi - lo), v["scale"]),
                     base + 2, 0.40)
            cv.circle(*pts[-1], 5, color)
        cv.text(12, h - 14, "↓ %s°" % fmt(v["min"]), 17, Theme.muted)
        cv.text(w - 10, h - 14, "↑ %s°" % fmt(v["max"]), 17, Theme.muted, 400, "r")


class Pump(Card):
    """cerpadlo-card"""

    def history(self):
        return [self.config["entity"]]

    def view(self, d):
        c = self.config
        relay, day0 = d.state(c["entity"]), logic.midnight(d.now, d.zone)
        segments, total = logic.runs(d.history.get(c["entity"]) or [], day0, d.now)
        return {"name": c.get("name", "Čerpadlo"), "on": relay["s"] == "on", "lost": relay["s"] in LOST,
                "enabled": d.state(c["enable"])["s"] != "off", "since": logic.ago(d.now - relay["lc"]),
                "runs": [(round(a, 3), round(b, 3)) for a, b in segments], "now": round((d.now - day0) / 86400, 3),
                "total": "dnes " + (logic.ago(total) if total >= 60 else "0 min")}

    def draw(self, cv, v):
        w, h = cv.w, cv.h
        cv.card(0, 0, w, h)
        color = Theme.accent if v["on"] else Theme.muted
        cv.circle(40, 42, 25, color, 0.22)
        cv.icon(40, 42, "pump", 30, color)
        cv.text(78, 25, v["name"], SMALL, Theme.muted)
        state = "Nedostupné" if v["lost"] else "Běží" if v["on"] else "Stojí"
        tw = cv.text(78, 54, state, 26, color if v["on"] else Theme.fg, 700)
        if not v["lost"]:
            cv.text(78 + tw + 10, 56, v["since"], SMALL, Theme.muted, max_width=w - 98 - tw)
        y, tl = h - 60, w - 28
        cv.rrect(14, y, tl, 10, 5, (255, 255, 255), 0.12)
        for a, b in v["runs"]:
            cv.rrect(14 + a * tl, y, max(2, b * tl), 10, 2, Theme.accent)
        cv.rrect(14 + v["now"] * tl, y - 3, 2, 16, 1, Theme.fg)
        cv.text(14, h - 24, v["total"], SMALL, Theme.muted)
        if v["enabled"]:
            cv.text(w - 14, h - 24, "povoleno", SMALL, Theme.muted, 400, "r")
        else:
            cv.text(w - 14, h - 24, "ZAKÁZÁNO", SMALL, Theme.red, 700, "r")


class Valves(Card):
    """ventily-card"""

    def view(self, d):
        c, valves = self.config, []
        for k in c.get("entities") or [k for k in d.states if k.startswith(c.get("prefix", "climate.termostat_"))]:
            s, name = d.state(k), d.name(k)
            name = name[10:] if name.lower().startswith("termostat ") else name
            valves.append((s["a"].get("hvac_action") != "heating", name, s["s"] in LOST))
        return {"name": c.get("name", "Ventily"), "valves": sorted(valves, key=lambda v: (v[0], v[1].lower()))}

    def draw(self, cv, v):
        w, h, valves = cv.w, cv.h, v["valves"]
        cv.card(0, 0, w, h)
        on = [name for idle, name, _ in valves if not idle]
        lost = sum(1 for x in valves if x[2])
        color = Theme.selected if on else Theme.muted
        cv.circle(40, 42, 25, color, 0.22)
        cv.icon(40, 42, "radiator", 30, color)
        cv.text(78, 25, v["name"], SMALL, Theme.muted)
        tw = cv.text(78, 54, str(len(on)), 26, color if on else Theme.fg, 700)
        cv.text(78 + tw + 8, 56, "z %d topí" % len(valves), SMALL, Theme.muted)
        n = max(1, len(valves))
        sw = (w - 28 - 5 * (n - 1)) / n
        for i, (idle, _, gone) in enumerate(valves):
            cv.rrect(14 + i * (sw + 5), h - 60, sw, 10, 3, Theme.red if gone else (255, 255, 255) if idle else Theme.selected,
                     0.7 if gone else 0.14 if idle else 1)
        if lost:
            cv.text(14, h - 24, "%d× nedostupný" % lost, SMALL, Theme.red, max_width=w - 28)
        else:
            cv.text(14, h - 24, ", ".join(on) or "žádný ventil netopí", SMALL, Theme.fg if on else Theme.muted, max_width=w - 28)


class Status(Card):
    """Lines with an icon: batteries (baterie-card) and tiles. config = {"batteries": [...], "tiles": [...]}"""
    LOW = 30

    def view(self, d):
        rows, batteries = [], []
        for e in self.config["batteries"]:
            level = d.number(e["entity"])
            batteries.append((-1 if level is None else level, e.get("name") or d.name(e["entity"])))
        if batteries:
            low = sorted(b for b in batteries if b[0] < self.LOW)
            worst = min(batteries)
            rows.append({"icon": "battery-alert" if low else "battery-check", "name": "Baterie", "bad": bool(low),
                         "text": ", ".join("%s %s" % (n, "?" if v < 0 else "%d %%" % v) for v, n in low) if low
                         else "v pořádku, min. %d %%" % worst[0]})
        for c in self.config["tiles"]:
            s = d.state(c["entity"])
            unit, value = s["a"].get("unit_of_measurement"), number(s["s"])
            text = {"on": "zapnuto", "off": "vypnuto", "unavailable": "nedostupné", "unknown": "neznámé"}.get(s["s"], s["s"])
            if value is not None:
                text = fmt(value, 0 if value == int(value) else 1)
            rows.append({"icon": c.get("icon") or s["a"].get("icon") or "information-outline", "bad": False,
                         "name": c.get("name") or d.name(c["entity"]), "text": text + (" " + unit if unit else "")})
        return rows

    def draw(self, cv, rows):
        cv.card(0, 0, cv.w, cv.h)
        rows = rows[:3]
        step = (cv.h - 8) / max(1, len(rows))
        for i, r in enumerate(rows):
            y = 4 + step * (i + 0.5)
            color, two = Theme.red if r["bad"] else Theme.accent, step >= 60
            cv.icon(32, y, r["icon"], 30, color)
            if two:
                cv.text(60, y - 13, r["name"], SMALL, Theme.muted, max_width=cv.w - 72)
                cv.text(60, y + 13, r["text"], TEXT, Theme.red if r["bad"] else Theme.fg, max_width=cv.w - 72)
            else:
                tw = cv.text(cv.w - 12, y, r["text"], SMALL, Theme.red if r["bad"] else Theme.fg, 600, "r", max_width=cv.w * 0.55)
                cv.text(60, y, r["name"], SMALL, Theme.muted, max_width=cv.w - 84 - tw)


class Heading(Card):
    def view(self, d):
        return [self.config["name"], self.config.get("icon")]

    def draw(self, cv, v):
        x = 2
        if v[1]:
            cv.icon(14, cv.h / 2, v[1], 26, Theme.accent)
            x = 34
        cv.text(x, cv.h / 2, v[0], TITLE, Theme.fg, 600)


class Thermostat(Card):
    """One tile of topeni-card: a valve or a group of valves."""
    MIN, MAX = 16.0, 26.0

    def view(self, d):
        states = [d.state(e) for e in self.config["entities"]]
        v = logic.valve_status([(s["s"], s["a"]) for s in states])
        v["name"] = self.config.get("name") or d.name(self.config["entities"][0])
        v["cur"] = None if v["cur"] is None else round(v["cur"], 1)
        return v

    def draw(self, cv, v):
        w, h = cv.w, cv.h
        cv.card(0, 0, w, h)
        hot, cur = v["kind"] == "heat", v["cur"]
        color = Theme.selected if hot else logic.temp_color(cur) if cur is not None else Theme.muted
        cv.icon(24, 21, "fire" if hot else "radiator-off" if v["kind"] == "off" else "radiator", 22, color)
        right = w - 12
        if v["target"] is not None:
            right -= cv.text(right, 21, ("až " if v["mixed"] else "") + fmt(v["target"]) + "°", SMALL, Theme.muted, 400, "r") + 6
            cv.icon(right - 8, 21, "target", 18, Theme.muted)
            right -= 26
        cv.text(42, 21, v["name"], TEXT, Theme.fg, max_width=right - 46)
        y = h - 20
        cv.text(12, y, fmt(cur) + "°", 23, color, 700)
        frac = lambda t: (logic.clamp(t, self.MIN, self.MAX) - self.MIN) / (self.MAX - self.MIN)
        tint = {"heat": Theme.selected, "cold": Theme.accent, "warm": Theme.selected}.get(v["kind"], Theme.muted)
        tw = cv.text(w - 12, y, v["text"], 17, tint, 400, "r")
        bx, bw = 88, w - 88 - 12 - tw - 14
        if bw > 40:
            cv.rrect(bx, y - 5, bw, 10, 5, (255, 255, 255), 0.12)
            if cur is not None:
                cv.gradient(bx, y - 5, max(10, frac(cur) * bw), 10, 5, logic.temp_color(self.MIN), logic.temp_color(cur))
            if v["target"] is not None:
                if hot and cur is not None and v["target"] > cur:
                    cv.rrect(bx + frac(cur) * bw, y - 5, (frac(v["target"]) - frac(cur)) * bw, 10, 0, Theme.selected, 0.45)
                cv.rrect(bx + frac(v["target"]) * bw - 1.5, y - 9, 3, 18, 1, Theme.fg)


class Lights(Card):
    """svetla-card"""

    def view(self, d):
        out = []
        for e in self.config.get("entities") or [k for k, s in d.states.items() if k.startswith("light.")
                                                 and isinstance(s["a"].get("group_entities"), list)]:
            e = e if isinstance(e, dict) else {"entity": e}
            if e["entity"] not in d.states:
                continue
            s, name = d.state(e["entity"]), d.name(e["entity"])
            name = name[7:] if name.lower().startswith("světla ") else name
            out.append({"name": e.get("name") or d.area(e["entity"]).get("name") or name, "on": s["s"] == "on",
                        "level": round((s["a"].get("brightness") or 255) / 2.55) if s["s"] == "on" else 0})
        return out

    def draw(self, cv, lights):
        cv.card(0, 0, cv.w, cv.h)
        if not lights:
            return
        w, mid = (cv.w - 10) / len(lights), cv.h / 2
        for i, l in enumerate(lights):
            x, color = 5 + i * w, Theme.selected if l["on"] else Theme.muted
            if l["on"]:
                cv.rrect(x + 3, 6, w - 6, cv.h - 12, 5, color, 0.16)
            cv.circle(x + 32, mid, 20, color, 1 if l["on"] else 0.18)
            cv.icon(x + 32, mid, "lightbulb-on" if l["on"] else "lightbulb-outline", 24, Theme.dark if l["on"] else color)
            cv.text(x + 62, mid - 13, l["name"], TEXT, Theme.fg if l["on"] else Theme.muted, max_width=w - 72)
            if l["on"]:
                cv.text(x + 62, mid + 14, "%d %%" % l["level"], SMALL, Theme.fg, 600)
                bx, bw = x + 122, w - 122 - 14
                cv.rrect(bx, mid + 10, bw, 8, 4, (255, 255, 255), 0.15)
                cv.rrect(bx, mid + 10, max(8, bw * l["level"] / 100.0), 8, 4, color)
            else:
                cv.text(x + 62, mid + 14, "zhasnuto", SMALL, Theme.muted, alpha=0.8)
