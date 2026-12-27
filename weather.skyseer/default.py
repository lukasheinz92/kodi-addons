"""sky-seer weather add-on. Kodi runs it with the location number (1..n) at start, every 30 minutes and
when the location is changed. It is a short script, there is no background service."""
import json
import sys
import urllib.parse
import urllib.request

import xbmc
import xbmcaddon
import xbmcgui

from resources.lib import logic

ADDON_ID = "weather.skyseer"
WINDOW_WEATHER = 12600
TIMEOUT = 10
ATTEMPTS = 3
RETRY_SECONDS = 5
RAW = "skyseer.raw"  # window property with the values of logic.REWRITTEN as sent


def log(msg, level=xbmc.LOGINFO):
    xbmc.log("[%s] %s" % (ADDON_ID, msg), level)


def get(server, path, **query):
    url = "%s%s?%s" % (server, path, urllib.parse.urlencode(query))
    with urllib.request.urlopen(url, timeout=TIMEOUT) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch(server, number, lang):
    locations = get(server, "/api/locations")["locations"]
    location = logic.pick_location(locations, number)
    return locations, get(server, "/api/forecast", location=location["id"], units="metric", lang=lang)


def main(argv):
    addon = xbmcaddon.Addon(ADDON_ID)
    server = logic.server_url(addon.getSetting("server"))
    if not server:
        log("no server address in the settings", xbmc.LOGWARNING)
        xbmcgui.Dialog().notification("sky-seer", addon.getLocalizedString(30003), xbmcgui.NOTIFICATION_WARNING)
        return

    lang = "cs" if xbmc.getLanguage(xbmc.ISO_639_1) == "cs" else "en"
    number = argv[1] if len(argv) > 1 else "1"
    monitor = xbmc.Monitor()
    window = xbmcgui.Window(WINDOW_WEATHER)
    for attempt in range(1, ATTEMPTS + 1):  # the network may not be up yet right after start
        try:
            locations, forecast = fetch(server, number, lang)
            props = logic.properties(locations, forecast, lang, xbmc.getRegion("tempunit"),
                                     xbmc.getRegion("speedunit"))
            break
        except Exception as exc:  # keep the last shown forecast on any failure
            log("attempt %d/%d failed: %r" % (attempt, ATTEMPTS, exc), xbmc.LOGWARNING)
            if attempt == ATTEMPTS or monitor.waitForAbort(RETRY_SECONDS):
                for key, value in json.loads(window.getProperty(RAW) or "{}").items():
                    window.setProperty(key, value)
                return

    for key, value in props.items():
        window.setProperty(key, value)
    window.setProperty(RAW, json.dumps({key: props[key] for key in logic.REWRITTEN}))
    log("updated: %s, %s °C, %s" % (props["Location"], props["Current.Temperature"], props["Current.Condition"]))


if __name__ == "__main__":
    main(sys.argv)
