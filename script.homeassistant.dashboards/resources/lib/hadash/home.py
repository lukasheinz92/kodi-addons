"""The panel on the home screen (see home_menu.py). A service, but it only looks twice a second whether the panel is visible;
data are loaded and drawn only then.

It is one long run on purpose: every start of a Python script costs Kodi about 4 MB that it never gives back, so a plugin
path refreshed every minute would use up the memory of a Raspberry Pi in one night."""
import time

import xbmc
import xbmcaddon
import xbmcgui

PREFIX = "HomeAssistant."
VISIBLE = ("Window.IsActive(home) + String.IsEqual(Container(9000).ListItem.Property(widget),HomeAssistantWidget)"
           " + !System.ScreenSaverActive")
REFRESH_SECONDS, RETRY_SECONDS = 60, 15


def run():
    monitor, window, due = xbmc.Monitor(), xbmcgui.Window(10000), 0
    while not monitor.waitForAbort(0.5):
        if not xbmc.getCondVisibility(VISIBLE):
            continue
        if window.getProperty(PREFIX + "reload"):  # the settings may have changed
            window.clearProperty(PREFIX + "reload")
            due = 0
        now = time.time()
        if now >= due or due - now > REFRESH_SECONDS:  # the second one: the clock was moved back
            due = now + (REFRESH_SECONDS if refresh(window) else RETRY_SECONDS)


def refresh(window):
    from . import render  # Pillow is loaded when the panel is used for the first time

    if not render.configured(xbmcaddon.Addon(render.ADDON_ID)):
        window.setProperty(PREFIX + "status", "Stiskněte OK a nastavte připojení")
        return False
    try:
        render.use_skin()
        window.setProperty(PREFIX + "image", render.picture("home"))
    except Exception as exc:
        render.log("panel: %r" % exc)
        window.setProperty(PREFIX + "status", render.problem(exc))
        return False
    now = time.localtime()
    window.setProperty(PREFIX + "time", "%d:%02d" % (now.tm_hour, now.tm_min))
    window.setProperty(PREFIX + "status", "")
    return True
