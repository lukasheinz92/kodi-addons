"""iCalendar -> events, month grid and agenda. No Kodi imports, so it can be unit-tested."""
import html
import re
from datetime import date, datetime, time, timedelta, timezone

from dateutil.rrule import rrulestr

try:
    from zoneinfo import ZoneInfo
except ImportError:  # Python < 3.9
    ZoneInfo = None

DAY = timedelta(days=1)
DEFAULT_COLOR = "4FA3FF"
TEXTS = {
    "en": {
        "days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
        "short": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
        "months": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
                   "November", "December"],
        "today": "Today", "tomorrow": "Tomorrow", "yesterday": "Yesterday", "all_day": "All day",
        "until": "until", "none": "No events", "untitled": "(no title)",
    },
    "cs": {
        "days": ["Pondělí", "Úterý", "Středa", "Čtvrtek", "Pátek", "Sobota", "Neděle"],
        "short": ["Po", "Út", "St", "Čt", "Pá", "So", "Ne"],
        "months": ["Leden", "Únor", "Březen", "Duben", "Květen", "Červen", "Červenec", "Srpen", "Září", "Říjen",
                   "Listopad", "Prosinec"],
        "months_of": ["ledna", "února", "března", "dubna", "května", "června", "července", "srpna", "září", "října",
                      "listopadu", "prosince"],
        "today": "Dnes", "tomorrow": "Zítra", "yesterday": "Včera", "all_day": "Celý den",
        "until": "do", "none": "Žádné události", "untitled": "(bez názvu)",
    },
}


# --- iCalendar -------------------------------------------------------------------------------------------------

_LINE = re.compile(r'^([A-Za-z0-9-]+)((?:;[^=:;]+=(?:"[^"]*"|[^";:,]*)(?:,(?:"[^"]*"|[^";:,]*))*)*):(.*)$', re.S)
_PARAM = re.compile(r';([^=:;]+)=((?:"[^"]*"|[^";])*)')


def parse_events(text):
    """VEVENTs as {NAME: [(params, value), ...]}; nested components such as alarms are ignored."""
    events, stack = [], []
    for line in re.sub(r"\r?\n[ \t]", "", text).splitlines():
        m = _LINE.match(line)
        if not m:
            continue
        name, value = m.group(1).upper(), m.group(3)
        if name == "BEGIN":
            stack.append(value.strip().upper())
            if stack[-1] == "VEVENT":
                events.append({})
        elif name == "END":
            if stack:
                stack.pop()
        elif stack and stack[-1] == "VEVENT":
            params = {k.upper(): v.strip('"') for k, v in _PARAM.findall(m.group(2))}
            events[-1].setdefault(name, []).append((params, value))
    return events


def zone(name):
    """Time zone by its TZID, None when unknown. Also takes /vendor/.../Europe/Prague."""
    if ZoneInfo is None or not name:
        return None
    for candidate in (name, "/".join(name.split("/")[-2:])):
        try:
            return ZoneInfo(candidate)
        except Exception:
            pass
    return None


def parse_time(value, params, default_tz=None):
    """(naive wall time, its zone or None = floating/local, is it a whole day). No strptime: it fails in Kodi
    from the second run on."""
    n = re.findall(r"\d+", value)
    d = n[0]
    day = datetime(int(d[:4]), int(d[4:6]), int(d[6:8]))
    if len(n) == 1:
        return day, None, True
    t = n[1].ljust(6, "0")
    wall = day.replace(hour=int(t[:2]), minute=int(t[2:4]), second=min(int(t[4:6]), 59))
    if value.strip().upper().endswith("Z"):
        return wall, timezone.utc, False
    return wall, zone(params.get("TZID")) or default_tz, False


def convert(wall, source, target):
    """Wall time in one zone -> naive wall time in another; None = the system zone."""
    if source is target:
        return wall
    return wall.replace(tzinfo=source).astimezone(target).replace(tzinfo=None)


def parse_duration(value):
    m = re.match(r"^([+-]?)P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?$", value.strip().upper())
    if not m:
        return timedelta(0)
    w, d, h, mi, s = (int(x or 0) for x in m.groups()[1:])
    delta = timedelta(weeks=w, days=d, hours=h, minutes=mi, seconds=s)
    return -delta if m.group(1) == "-" else delta


def unescape(text):
    return re.sub(r"\\(.)", lambda m: "\n" if m.group(1) in "nN" else m.group(1), text)


def plain(text):
    """Descriptions from Google/Outlook are often HTML."""
    if re.search(r"<(br|p|a|b|i|u|ul|li|div|span|html)\b[^>]*>", text, re.I):
        text = re.sub(r"<(br|/p|/div|/li)\b[^>]*>", "\n", text, flags=re.I)
        text = html.unescape(re.sub(r"<[^>]+>", "", text))
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _text(event, name):
    return unescape(event[name][0][1]).strip() if name in event else ""


def _times(event, name, tz, local):
    """Values of EXDATE/RDATE/RECURRENCE-ID as wall times in the zone of the event."""
    for params, value in event.get(name, []):
        for part in value.split(","):
            try:
                wall, source, whole = parse_time(part.split("/")[0], params, tz)
            except (IndexError, ValueError):
                continue
            yield (wall if whole else convert(wall, source or local, tz or local)), whole


def _starts(event, start, tz, whole, local, lo, hi):
    """Wall times of all occurrences between lo and hi."""
    found = {start}
    for _, rule in event.get("RRULE", []):
        m = re.search(r"UNTIL=([0-9TZ]+)", rule, re.I)
        if m:  # dateutil insists on UNTIL and the start being of the same kind
            until, source, until_day = parse_time(m.group(1), {}, tz)
            if whole:
                until = datetime.combine(until.date(), time())
            elif until_day:
                until += DAY - timedelta(seconds=1)
            else:
                until = convert(until, source or local, tz or local)
            rule = rule.replace(m.group(0), "UNTIL=" + until.strftime("%Y%m%dT%H%M%S"))
        try:
            found.update(rrulestr(rule, dtstart=start).between(lo, hi, inc=True))
        except (ValueError, TypeError, KeyError):
            pass  # broken rule: at least the first occurrence is shown
    found.update(wall for wall, _ in _times(event, "RDATE", tz, local))
    for wall, day in _times(event, "EXDATE", tz, local):
        found = {s for s in found if (s.date() != wall.date() if day else s != wall)}
    return found


def expand(text, first, last, local=None):
    """Occurrences touching the days first..last (inclusive) in local time, from one iCalendar object."""
    parsed = parse_events(text)
    overrides = {}
    for event in parsed:
        if "RECURRENCE-ID" in event:
            overrides.setdefault(_text(event, "UID"), []).append(event)
    lo, hi = datetime.combine(first, time()), datetime.combine(last + DAY, time())
    result = []
    for event in parsed:
        try:
            wall, tz, whole = parse_time(event["DTSTART"][0][1], event["DTSTART"][0][0])
            if "DTEND" in event:
                end, end_tz, _ = parse_time(event["DTEND"][0][1], event["DTEND"][0][0])
                length = convert(end, end_tz or local, timezone.utc) - convert(wall, tz or local, timezone.utc) \
                    if not whole else end - wall
            elif "DURATION" in event:
                length = parse_duration(event["DURATION"][0][1])
            else:
                length = DAY if whole else timedelta(0)
        except (KeyError, IndexError, ValueError):
            continue
        length = max(length, DAY if whole else timedelta(0))

        if "RECURRENCE-ID" in event:
            starts = {wall}
        else:
            starts = _starts(event, wall, tz, whole, local, lo - length - DAY, hi + DAY)
            for other in overrides.get(_text(event, "UID"), []):
                for moved, day in _times(other, "RECURRENCE-ID", tz, local):
                    starts = {s for s in starts if (s.date() != moved.date() if day else s != moved)}
        if _text(event, "STATUS").upper() == "CANCELLED":
            continue
        for s in starts:
            if whole:
                begin, end = s, s + length
            else:
                utc = convert(s, tz or local, timezone.utc)
                begin, end = convert(s, tz or local, local), convert(utc + length, timezone.utc, local)
            if begin < hi and (end > lo or begin >= lo):
                title, mark = split_mark(_text(event, "SUMMARY"))
                result.append({"start": begin, "end": end, "all_day": whole, "title": title, "mark": mark,
                               "location": plain(_text(event, "LOCATION")).replace("\n", ", "),
                               "description": plain(_text(event, "DESCRIPTION"))})
    return result


# Kodi's fonts have no emoji. A leading coloured circle or square gives the event its colour instead.
_EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D\u20E3]+")
_MARKS = {
    "FF6B6B": "\U0001F534\U0001F7E5", "FF9F43": "\U0001F7E0\U0001F7E7", "F5C842": "\U0001F7E1\U0001F7E8",
    "5CC46C": "\U0001F7E2\U0001F7E9", "4FA3FF": "\U0001F535\U0001F7E6", "B583F5": "\U0001F7E3\U0001F7EA",
    "B9835A": "\U0001F7E4\U0001F7EB", "8C96A1": "\u26AB\u2B1B", "E8ECF0": "\u26AA\u2B1C",
}


def split_mark(title):
    """(title without emoji, RRGGBB of its leading coloured mark or None); an emoji-only title stays."""
    color = next((c for c, marks in _MARKS.items() if title[:1] and title[0] in marks), None)
    return re.sub(r" {2,}", " ", _EMOJI.sub("", title)).strip() or title, color


# --- views -----------------------------------------------------------------------------------------------------

def rgb(value):
    """CalDAV colour -> RRGGBB, lightened so it can be read on the dark background."""
    m = re.match(r"^#?([0-9a-fA-F]{6})", value or "")
    c = [int((m.group(1) if m else DEFAULT_COLOR)[i:i + 2], 16) for i in (0, 2, 4)]
    light = (0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]) / 255
    if light < 0.55:
        k = (0.55 - light) / (1 - light)
        c = [round(x + (255 - x) * k) for x in c]
    return "%02X%02X%02X" % tuple(c)


def last_day(event):
    """An event ending at midnight does not reach into the next day."""
    end = event["end"]
    return (end - timedelta(microseconds=1) if end > event["start"] else end).date()


def by_day(events):
    """{day: events}, whole-day and continuing events first."""
    days = {}
    for e in events:
        d, last = e["start"].date(), last_day(e)
        while d <= last:
            days.setdefault(d, []).append(e)
            d += DAY
    for d, items in days.items():
        items.sort(key=lambda e: (not e["all_day"], e["start"], e["title"]))
    return days


def grid(day):
    """The 42 days shown for the month of the given day, from Monday."""
    first = day.replace(day=1)
    first -= first.weekday() * DAY
    return [first + i * DAY for i in range(42)]


def add_months(day, count):
    index = day.year * 12 + day.month - 1 + count
    year, month = index // 12, index % 12 + 1
    following = date(year + month // 12, month % 12 + 1, 1)
    return date(year, month, min(day.day, (following - DAY).day))


def load_range(day):
    """Days to download when the month of the given day is not loaded: two months back, a year ahead."""
    return add_months(day.replace(day=1), -2), add_months(day.replace(day=1), 13)


def agenda(days, start, limit=60):
    """[(day, event)] from the start day on; events lasting several days only once."""
    items = [(start, e) for e in days.get(start, [])]
    for d in sorted(d for d in days if d > start):
        items += [(d, e) for e in days[d] if e["start"].date() == d]
        if len(items) >= limit:
            break
    return items[:limit]


def clock(t):
    return "%d:%02d" % (t.hour, t.minute)


def long_date(d, lang):
    t = TEXTS[lang]
    if lang == "cs":
        return "%s %d. %s" % (t["days"][d.weekday()], d.day, t["months_of"][d.month - 1])
    return "%s, %s %d" % (t["days"][d.weekday()], t["months"][d.month - 1], d.day)


def short_date(d, lang):
    return "%d. %d." % (d.day, d.month) if lang == "cs" else "%s %d" % (TEXTS[lang]["months"][d.month - 1][:3], d.day)


def relative(d, today, lang):
    n, t = (d - today).days, TEXTS[lang]
    if n in (-1, 0, 1):
        return t[{-1: "yesterday", 0: "today", 1: "tomorrow"}[n]]
    if lang == "cs":
        if n > 0:
            return "Za %d %s" % (n, "dny" if n < 5 else "dní")
        return "Před %d dny" % -n
    return "In %d days" % n if n > 0 else "%d days ago" % -n


def when(event, day, lang):
    """Time of the event as shown on one day of the agenda."""
    t, last = TEXTS[lang], last_day(event)
    if last > event["start"].date():
        if event["all_day"]:
            return "%s %s" % (t["until"], short_date(last, lang)) if last > day else t["all_day"]
        begin = clock(event["start"]) if event["start"].date() == day else ""
        until = clock(event["end"]) if last == day else "%s %s" % (short_date(last, lang), clock(event["end"]))
        return "%s – %s" % (begin, until) if begin else "%s %s" % (t["until"], until)
    if event["all_day"]:
        return t["all_day"]
    if event["end"] == event["start"]:
        return clock(event["start"])
    return "%s – %s" % (clock(event["start"]), clock(event["end"]))


def full_when(event, lang):
    """Date and time for the event detail."""
    first, last = event["start"].date(), last_day(event)
    if first == last:
        return "%s  ·  %s" % (long_date(first, lang), when(event, first, lang))
    if event["all_day"]:
        return "%s – %s" % (long_date(first, lang), long_date(last, lang))
    return "%s %s – %s %s" % (long_date(first, lang), clock(event["start"]), long_date(event["end"].date(), lang),
                              clock(event["end"]))
