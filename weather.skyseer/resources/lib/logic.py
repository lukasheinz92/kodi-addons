"""sky-seer JSON -> properties of Kodi's weather window. No Kodi imports, so it can be unit-tested."""
import re
from datetime import date, datetime, timezone

try:
    from zoneinfo import ZoneInfo
except ImportError:  # Python < 3.9
    ZoneInfo = None

HOURS = 24
DAYS = 8
# Kodi rewrites these in place after every run ("88" -> "88%"), so they must be set again even if a run fails.
REWRITTEN = ("Current.Humidity", "Current.Wind", "Current.WindDirection")
MAPS = 5
ICON_PATH = "resource://resource.images.weathericons.default/%s.png"

# condition -> (day, night) number of Kodi's weather icons
ICONS = {
    "clear": (32, 31), "partly": (30, 29), "cloudy": (26, 26), "fog": (20, 20), "drizzle": (9, 9),
    "rain": (12, 12), "sleet": (5, 5), "snow": (16, 16), "showers": (39, 45), "storm": (4, 4),
}
TEXTS = {
    "en": {"clear": "Clear", "partly": "Partly cloudy", "cloudy": "Cloudy", "fog": "Fog", "drizzle": "Drizzle",
           "rain": "Rain", "sleet": "Sleet", "snow": "Snow", "showers": "Showers", "storm": "Thunderstorm",
           "": "Unknown", "stale": "old data"},
    "cs": {"clear": "Jasno", "partly": "Polojasno", "cloudy": "Zataženo", "fog": "Mlha", "drizzle": "Mrholení",
           "rain": "Déšť", "sleet": "Déšť se sněhem", "snow": "Sněžení", "showers": "Přeháňky", "storm": "Bouřky",
           "": "Neznámo", "stale": "stará data"},
}
WEEKDAYS = {
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    "cs": ["Pondělí", "Úterý", "Středa", "Čtvrtek", "Pátek", "Sobota", "Neděle"],
}
WINDS = {
    "en": ["N", "NE", "E", "SE", "S", "SW", "W", "NW"],
    "cs": ["S", "SV", "V", "JV", "J", "JZ", "Z", "SZ"],
}


def server_url(raw):
    url = (raw or "").strip().rstrip("/")
    if url and "://" not in url:
        url = "http://" + url
    return url


def pick_location(locations, number):
    """Kodi's 1-based location number; anything invalid means the first (default) location."""
    try:
        index = int(number) - 1
    except (TypeError, ValueError):
        index = 0
    return locations[index if 0 <= index < len(locations) else 0]


def number(value):
    """Whole number as text, "" when unknown."""
    return "" if value is None else "%d" % round(value)


def temperature(celsius, unit, digits=0):
    """Number as text in Kodi's temperature unit, "" when unknown."""
    if celsius is None:
        return ""
    value = round(celsius * 1.8 + 32 if unit == "°F" else celsius, digits)
    return str(int(value)) if digits == 0 else "%.*f" % (digits, value + 0.0)


def with_unit(celsius, unit):
    text = temperature(celsius, unit, 1)
    return text and text + ("°F" if unit == "°F" else "°C")


def percent(value):
    return "" if value is None else "%d%%" % round(value)


def wind_direction(degrees, lang):
    return "" if degrees is None else WINDS[lang][int((degrees % 360 + 22.5) // 45) % 8]


def speed(kmh, unit):
    if kmh is None:
        return ""
    factor, label = {"mph": (1 / 1.609344, "mph"), "m/s": (1 / 3.6, "m/s")}.get(unit, (1, "km/h"))
    return "%d %s" % (round(kmh * factor), label)


def icon(condition, is_day=True):
    codes = ICONS.get(condition)
    return "na" if codes is None else str(codes[0 if is_day else 1])


def local_time(text, tz_name):
    """RFC 3339 UTC time (with or without fractions) -> datetime in the location's time zone."""
    # Not strptime: in Kodi it raises "'NoneType' object is not callable" from the second run on.
    utc = datetime(*(int(x) for x in re.findall(r"\d+", text)[:6]), tzinfo=timezone.utc)
    zone = None
    if ZoneInfo is not None:
        try:
            zone = ZoneInfo(tz_name)
        except Exception:  # no time zone database: fall back to the system zone
            zone = None
    return utc.astimezone(zone)


def clock(text, tz_name):
    if not text:
        return ""
    t = local_time(text, tz_name)
    return "%d:%02d" % (t.hour, t.minute)


def day_month(d):
    return "%d. %d." % (d.day, d.month)


def properties(locations, forecast, lang, temp_unit="°C", speed_unit="km/h"):
    """All properties to set. Slots without data get "" so nothing stays from an earlier forecast."""
    texts, tz = TEXTS[lang], forecast["location"].get("timezone")
    current = forecast.get("current") or {}
    hourly = forecast.get("hourly") or []
    daily = forecast.get("daily") or []
    this_hour = hourly[0] if hourly else {}
    today = daily[0] if daily else {}

    def text(condition):
        return texts.get(condition or "", texts[""])

    def now(field):
        return (current.get(field) or {}).get("v")

    p = {"Locations": str(len(locations))}
    for i, loc in enumerate(locations, 1):
        p["Location%d" % i] = loc["name"]

    code = icon(current.get("condition"), current.get("is_day", True))
    updated = local_time(forecast["updated_at"], tz) if forecast.get("updated_at") else None
    p.update({
        "Location": forecast["location"]["name"],
        "WeatherProvider": "sky-seer" + (" (%s)" % texts["stale"] if forecast.get("stale") else ""),
        "WeatherProviderLogo": "",
        "Updated": "%s %d:%02d" % (day_month(updated), updated.hour, updated.minute) if updated else "",
        "Current.Location": forecast["location"]["name"],  # Weather.Location on the home screen
        "Current.Condition": current.get("text") or text(current.get("condition")),
        "Current.Temperature": temperature(now("temperature"), "°C"),  # Kodi converts this one itself
        "Current.FeelsLike": temperature(now("feels_like"), temp_unit),
        "Current.Humidity": number(now("humidity")),  # Kodi appends the % itself
        "Current.Pressure": number(now("pressure")),
        "Current.Wind": number(now("wind_speed")),  # km/h; Kodi makes "From NW at 8 km/h" of it
        "Current.WindDirection": wind_direction(now("wind_dir"), lang),
        "Current.WindGust": speed(now("wind_gust"), speed_unit),
        "Current.Cloudiness": percent(now("cloud_cover")),
        "Current.Precipitation": percent(this_hour.get("precip_prob")),
        "Current.UVIndex": "",
        "Current.DewPoint": "",
        "Current.OutlookIcon": code + ".png",
        "Current.ConditionIcon": ICON_PATH % code,
        "Current.FanartCode": code,
        "Today.Sunrise": clock(today.get("sunrise"), tz),
        "Today.Sunset": clock(today.get("sunset"), tz),
        "Alerts": "",
        "Map.IsFetched": "",
    })
    for i in range(1, MAPS + 1):
        for key in ("Area", "Layer", "Legend", "Heading"):
            p["Map.%d.%s" % (i, key)] = ""

    for i in range(HOURS):
        h = hourly[i] if i < len(hourly) else None
        v = dict.fromkeys(("Time", "LongDate", "ShortDate", "Temperature", "FeelsLike", "Humidity", "Precipitation",
                           "Cloudiness", "WindSpeed", "WindDirection", "Outlook", "OutlookIcon", "FanartCode"), "")
        if h:
            t = local_time(h["time"], tz)
            code = icon(h.get("condition"), h.get("is_day", True))
            v.update({
                "Time": "%d:%02d" % (t.hour, t.minute), "LongDate": day_month(t), "ShortDate": day_month(t),
                "Temperature": with_unit(h.get("temp"), temp_unit),
                "FeelsLike": with_unit(h.get("feels_like"), temp_unit),
                "Humidity": percent(h.get("humidity")), "Precipitation": percent(h.get("precip_prob")),
                "WindSpeed": speed(h.get("wind_speed"), speed_unit),
                "WindDirection": wind_direction(h.get("wind_dir"), lang),
                "Outlook": text(h.get("condition")), "OutlookIcon": code + ".png", "FanartCode": code,
            })
        for key, value in v.items():
            p["Hourly.%d.%s" % (i + 1, key)] = value

    for i in range(DAYS):
        d = daily[i] if i < len(daily) else None
        v = dict.fromkeys(("LongDay", "ShortDay", "LongDate", "ShortDate", "HighTemperature", "LowTemperature",
                           "Precipitation", "Outlook", "OutlookIcon", "FanartCode"), "")
        k = dict.fromkeys(("Title", "HighTemp", "LowTemp", "Outlook", "OutlookIcon", "FanartCode"), "")
        if d:
            day = date(*(int(x) for x in d["date"].split("-")))
            name, code = WEEKDAYS[lang][day.weekday()], icon(d.get("condition"))
            v.update({
                "LongDay": name, "ShortDay": name[:2], "LongDate": day_month(day), "ShortDate": day_month(day),
                "HighTemperature": with_unit(d.get("temp_max"), temp_unit),
                "LowTemperature": with_unit(d.get("temp_min"), temp_unit),
                "Precipitation": percent(d.get("precip_prob")),
                "Outlook": text(d.get("condition")), "OutlookIcon": code + ".png", "FanartCode": code,
            })
            k.update({
                "Title": name, "Outlook": v["Outlook"], "OutlookIcon": ICON_PATH % code, "FanartCode": code,
                "HighTemp": temperature(d.get("temp_max"), "°C"),  # Kodi converts these itself
                "LowTemp": temperature(d.get("temp_min"), "°C"),
            })
        for key, value in v.items():
            p["Daily.%d.%s" % (i + 1, key)] = value
        for key, value in k.items():
            p["Day%d.%s" % (i, key)] = value

    p["Current.IsFetched"] = "true"
    p["Today.IsFetched"] = "true" if daily else ""
    p["Hourly.IsFetched"] = "true" if hourly else ""
    p["Daily.IsFetched"] = "true" if daily else ""
    return p
