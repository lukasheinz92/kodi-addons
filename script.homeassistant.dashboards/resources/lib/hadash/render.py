"""Draws the page into a picture for the skin: colours and font of the skin, files in special://temp."""
import json
import os
import re
import time
import xml.etree.ElementTree as ET

import xbmc
import xbmcaddon
import xbmcvfs

from . import canvas, cards, connection
from .page import Page

ADDON_ID = "script.homeassistant.dashboards"


def log(msg, level=xbmc.LOGWARNING):
    xbmc.log("[%s] %s" % (ADDON_ID, msg), level)


def _setting(name):
    query = {"jsonrpc": "2.0", "id": 1, "method": "Settings.GetSettingValue", "params": {"setting": "lookandfeel." + name}}
    return (json.loads(xbmc.executeJSONRPC(json.dumps(query))).get("result") or {}).get("value") or ""


def _colors():
    out, chosen = {}, _setting("skincolors")
    for name in ("defaults", "" if chosen == "SKINDEFAULT" else re.sub(r"\.xml$", "", chosen)):
        path = xbmcvfs.translatePath("special://skin/colors/%s.xml" % name)
        if name and os.path.isfile(path):
            out.update((c.get("name"), (c.text or "").strip()) for c in ET.parse(path).getroot().iter("color"))
    return out


def _fonts():
    """(regular, bold) files of the chosen font set; None = not found."""
    folder = xbmcvfs.translatePath("special://skin/")
    files = [os.path.join(folder, d, "Font.xml") for d in ("xml", "1080i", "16x9")]
    path = next((f for f in files if os.path.isfile(f)), None)
    if not path:
        return None, None
    sets = {s.get("id"): s for s in ET.parse(path).getroot().iter("fontset")}
    chosen = sets.get(_setting("font")) or next(iter(sets.values()))
    names = {f.findtext("name"): f.findtext("filename") for f in chosen.iter("font")}

    def find(name):
        places = ("special://skin/fonts/%s", "special://xbmc/media/Fonts/%s")
        paths = [xbmcvfs.translatePath(p % name) for p in places] if name else []
        return next((p for p in paths if os.path.isfile(p)), None)
    regular = find(names.get("font12") or names.get("font13"))
    bold = find(names.get("font30_title"))
    return regular, None if bold == regular else bold


_used = []


def use_skin():
    skin = [xbmc.getSkinDir(), _setting("skincolors"), _setting("font")]
    if skin == _used:
        return
    _used[:] = skin
    for read, apply in ((_colors, canvas.set_theme), (lambda: _fonts(), lambda f: canvas.set_fonts(*f))):
        try:
            apply(read())
        except Exception as exc:  # another skin: the default look
            log("skin: %r" % exc)


def configured(addon):
    return bool(connection.ws_url(addon.getSetting("url")) and addon.getSetting("token")
                and connection.paths(addon.getSetting("dashboard")))


def picture(kind, data=None, **size):
    """Loads the data, draws the page and returns the path of the new PNG. kind = prefix of the file name.

    The last picture of the kind stays (it may still be fading out), older ones are deleted. The name is never reused:
    Kodi would show the old content of the same file."""
    addon = xbmcaddon.Addon(ADDON_ID)
    data = data or cards.Data()
    page = connection.load(addon.getSetting("url"), addon.getSetting("token"), connection.paths(addon.getSetting("dashboard")),
                           data, lambda configs: Page(configs, **size), log)
    image = page.draw(page.changed(data))
    folder = xbmcvfs.translatePath("special://temp/%s" % ADDON_ID)
    os.makedirs(folder, exist_ok=True)
    old = sorted(f for f in os.listdir(folder) if f.startswith(kind + "-"))
    path = os.path.join(folder, "%s-%d.png" % (kind, int(time.time() * 1000)))
    image.save(path, compress_level=1)
    for name in old[:-1]:
        try:
            os.remove(os.path.join(folder, name))
        except OSError:
            pass
    return path


def problem(exc):
    """Text for the user."""
    if isinstance(exc, PermissionError):
        return "Home Assistant odmítl přístupový token"
    return "Bez spojení s Home Assistantem"
