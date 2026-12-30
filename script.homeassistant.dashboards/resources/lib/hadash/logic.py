"""Everything that can be computed without Kodi and without drawing: colours, series, texts, the layout grid."""
import math
from datetime import datetime, timezone

COLD, WARM = (59, 130, 246), (255, 129, 0)
ROOM, OUTDOOR = (18, 22.5), (-8, 15)  # ≤ first = fully blue, ≥ second = fully orange
GREY = (138, 155, 168)


def clamp(v, lo, hi):
    return min(hi, max(lo, v))


def number(text):
    """State as a number, None when it has no usable value."""
    try:
        v = float(text)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def fmt(v, digits=1):
    if v is None:
        return "–"
    s = "%.*f" % (digits, v)
    if float(s) == 0:
        s = s.lstrip("-")
    return s.replace(".", ",").replace("-", "−")


# ---- colours (same OKLab blend as topeni-card.js) ----

def _lin(c):
    c /= 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _srgb(c):
    return 255 * (12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055)


def _oklab(rgb):
    r, g, b = map(_lin, rgb)
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return (0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s,
            1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s,
            0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s)


def _rgb(lab):
    L, a, b = lab
    l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s = (L - 0.0894841775 * a - 1.291485548 * b) ** 3
    out = (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
           -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
           -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s)
    return tuple(int(round(clamp(_srgb(max(c, 0)), 0, 255))) for c in out)


_LAB = [_oklab(COLD), _oklab(WARM)]


def set_scale(cold, warm):
    _LAB[:] = _oklab(cold), _oklab(warm)


def temp_color(t, scale=ROOM):
    if t is None:
        return GREY
    f = clamp((t - scale[0]) / (scale[1] - scale[0]), 0, 1)
    return _rgb([c + (w - c) * f for c, w in zip(*_LAB)])


def ago(seconds):
    m = max(0, int(round(seconds / 60)))
    if m < 1:
        return "právě teď"
    if m < 60:
        return "%d min" % m
    return "%d h%s" % (m // 60, " %d min" % (m % 60) if m % 60 else "")


def local(ts, zone=None):
    """Time stamp → datetime in the zone (None = the zone of this device)."""
    return datetime.fromtimestamp(ts, timezone.utc).astimezone(zone)


def parse_iso(text):
    """ISO time → time stamp. By hand: Kodi's Python fails on a repeated strptime and 3.9 can't read 'Z'."""
    text = text.strip()
    d, t = text[:10].split("-"), text[11:]
    offset = 0
    if t.endswith("Z"):
        t = t[:-1]
    else:
        for sign in "+-":
            if sign in t:
                t, o = t.split(sign)
                offset = (1 if sign == "+" else -1) * (int(o[:2]) * 3600 + int(o[-2:]) * 60)
    p = (t.split(":") + ["0", "0"])[:3]
    base = datetime(int(d[0]), int(d[1]), int(d[2]), int(p[0]), int(p[1]), tzinfo=timezone.utc)
    return base.timestamp() + float(p[2]) - offset


def midnight(now, zone=None):
    return local(now, zone).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()


# ---- history ----

def history_points(raw):
    """Rows of history/history_during_period → [(time stamp, state)]."""
    return [(r.get("lc", r.get("lu")), r.get("s")) for r in raw or []]


def series(points, current, now, hours=24, n=72):
    """Bucket averages of the step data → a smooth line; the same steps as teplota-card."""
    start = now - hours * 3600
    pts = [(max(t, start), v) for t, v in points if v is not None]
    if current is not None:
        pts.append((now, current))
    if not pts:
        return [], []
    size = (now - start) / n
    out, j, last = [], 0, pts[0][1]
    for i in range(n + 1):
        b0 = start + i * size
        total = count = 0
        while j < len(pts) and pts[j][0] < b0 + size:
            last = pts[j][1]
            if pts[j][0] >= b0:
                total += last
                count += 1
            j += 1
        v = (total + last) / (count + 1) if count else last
        if b0 >= pts[0][0] - size:
            out.append((min(b0 + size / 2, now), v))
    if current is not None and out:
        out[-1] = (now, current)
    return out, pts


def trend(pts, current, now):
    """Change over the last hour, None when unknown."""
    if current is None or not pts:
        return None
    before = [v for t, v in pts if t <= now - 3600]
    return current - (before[-1] if before else pts[0][1])


def runs(points, day0, now):
    """Today's "on" intervals as fractions of the day, and their total in seconds."""
    out, total = [], 0
    for i, (t, state) in enumerate(points):
        if state != "on":
            continue
        a, b = max(t, day0), points[i + 1][0] if i + 1 < len(points) else now
        if b > a:
            total += b - a
            out.append(((a - day0) / 86400, (b - a) / 86400))
    return out, total


# ---- weather texts (sky-seer) ----

DAYS = ("po", "út", "st", "čt", "pá", "so", "ne")


def day_label(date, i):
    if i < 2:
        return ("Dnes", "Zítra")[i] if i >= 0 else ""
    y, m, d = map(int, date.split("-"))
    return DAYS[datetime(y, m, d).weekday()]


def nowcast(n):
    """(text, is it wet) for the next hour."""
    if not n:
        return "", False
    if n.get("raining"):
        end = n.get("ends_in")
        return ("Příští hodinu bude pršet" if end is None else "Prší, přestane za ~%d min" % end), True
    start = n.get("starts_in")
    if start is not None:
        return ("Začíná pršet" if start <= 0 else "Déšť za ~%d min" % start), True
    return "Příští hodinu bez srážek", False


def icon_name(condition, is_day=True):
    if not condition:
        return "unknown"
    if condition in ("clear", "partly", "showers"):
        return condition + ("-day" if is_day else "-night")
    return condition


# ---- layout ----

def visible(card):
    """`visibility` screen conditions, evaluated for a wide screen; other conditions count as met."""
    for cond in card.get("visibility") or []:
        if cond.get("condition") == "screen":
            q = (cond.get("media_query") or "").replace(" ", "")
            if "max-width:" in q and float(q.split("max-width:")[1].split("px")[0]) < 1920:
                return False
    return True


def _title(card):
    return card.get("type") == "heading" and card.get("heading_style") != "subtitle"


def collect(configs):
    """Everything from the given dashboards sorted for one page, every card once.

    {"weather": card, "pumps": [], "valves": card, "lights": card, "batteries": [entities], "tiles": [], "charts": [],
     "floors": [{"name", "icon", "charts": [], "valves": [{"name", "entities": []}]}], "ignored": [types]}"""
    out = {"weather": None, "pumps": [], "valves": None, "lights": None, "batteries": [], "tiles": [], "charts": [],
           "floors": [], "ignored": []}
    charts = []
    for config in configs:
        for view in config.get("views") or []:
            for section in view.get("sections") or [{"cards": view.get("cards") or []}]:
                floor = None
                for card in section.get("cards") or []:
                    kind = card.get("type", "")
                    if not visible(card) or kind == "entity-filter":  # low batteries, the page shows them anyway
                        continue
                    if kind == "heading":
                        if _title(card):
                            floor = {"name": card.get("heading", ""), "icon": card.get("icon"), "charts": [], "valves": []}
                            out["floors"].append(floor)
                    elif kind == "custom:sky-seer-card":
                        out["weather"] = out["weather"] or card
                    elif kind == "custom:cerpadlo-card" and card.get("entity") and card.get("enable"):
                        if card["entity"] not in [c["entity"] for c in out["pumps"]]:
                            out["pumps"].append(card)
                    elif kind == "custom:ventily-card":
                        out["valves"] = out["valves"] or card
                    elif kind == "custom:svetla-card":
                        out["lights"] = out["lights"] or card
                    elif kind == "custom:teplota-card" and card.get("entity"):
                        charts.append((card, floor))
                    elif kind == "custom:topeni-card":
                        valves = []
                        for e in card.get("entities") or []:
                            e = e if isinstance(e, dict) else {"entity": e}
                            members = [m["entity"] if isinstance(m, dict) else m for m in e.get("entities") or [e]]
                            valves.append({"name": e.get("group") or e.get("name"), "entities": members})
                        if floor is None:
                            floor = {"name": "Termostaty", "icon": "mdi:radiator", "charts": [], "valves": []}
                            out["floors"].append(floor)
                        floor["valves"] += valves
                    elif kind == "custom:baterie-card":
                        out["batteries"] += [e if isinstance(e, dict) else {"entity": e} for e in card.get("entities") or []]
                    elif kind == "tile" and card.get("entity"):
                        if not card.get("hide_state"):  # without its state it is only a button
                            out["tiles"].append(card)
                    else:
                        out["ignored"].append(kind)
    used = set()
    for card, floor in sorted(charts, key=lambda c: c[1] is None):  # the place on a floor wins
        if card["entity"] not in used:
            used.add(card["entity"])
            (floor or out)["charts"].append(card)
    out["floors"] = [f for f in out["floors"] if f["charts"] or f["valves"]]
    return out


def valve_status(valves):
    """One thermostat, or a group of them as one, like a tile of topeni-card. valves: [(state, attributes)]

    {"cur", "target", "text", "kind": heat | cold | warm | ok | off, "mixed": different targets}"""
    alive = [(s, a) for s, a in valves if s not in ("unavailable", "unknown", None)]
    on = [a for s, a in alive if s != "off"]
    curs = [c for c in (number(a.get("current_temperature")) for _, a in alive) if c is not None]
    targets = [t for t in (number(a.get("temperature")) for a in on) if t is not None]
    heating = sum(1 for a in on if a.get("hvac_action") == "heating")
    out = {"cur": sum(curs) / len(curs) if curs else None, "target": max(targets) if targets else None,
           "mixed": bool(targets) and max(targets) - min(targets) >= 0.01, "text": "", "kind": "off"}
    if not alive:
        out["text"] = "nedostupné"
    elif not on:
        out["text"] = "vypnuto"
    else:
        missing = 0 if out["cur"] is None or out["target"] is None else out["target"] - out["cur"]
        if heating:
            count = " %d/%d" % (heating, len(on)) if len(valves) > 1 else ""
            out["text"], out["kind"] = "topí" + count + (", chybí %s°" % fmt(missing) if missing > 0.05 else ""), "heat"
        elif missing > 0.5:
            out["text"], out["kind"] = "čeká, chybí %s°" % fmt(missing), "cold"
        elif missing < -0.5:
            out["text"], out["kind"] = "nad cílem +%s°" % fmt(-missing), "warm"
        else:
            out["text"], out["kind"] = "v cíli", "ok"
    return out
