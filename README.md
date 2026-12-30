# kodi-addons

Kodi add-ons by lukasheinz92, published as a Kodi repository on GitHub Pages:
<https://lukasheinz92.github.io/kodi-addons/>

| Add-on | What it does |
|---|---|
| [`service.guide.autonow`](service.guide.autonow) – Guide Auto-Now | Re-opens the TV guide on the current time after it was left open and idle (e.g. TV switched off overnight). Only when nothing is playing. Idle time configurable, 1–1440 minutes (default 10). |
| [`weather.skyseer`](weather.skyseer) – Sky Seer | Weather provider for a self-hosted Sky Seer server: current conditions, 24 hours, 8 days, all locations of the server. No background service, no images. |
| [`script.calendar.caldav`](script.calendar.caldav) – Calendar | Read-only month view with an agenda for the calendars of a CalDAV server (Radicale and others). Works offline with the last data, nothing runs in the background. |
| [`script.homeassistant.dashboards`](script.homeassistant.dashboards) – Home Assistant Dashboards | One read-only page from the chosen Lovelace dashboards in the colours and font of the skin, optionally in the main menu of Estuary MOD V2. Knows the author's custom cards (`topeni-card.js`, sky-seer), `tile` and `heading`. Czech texts. Data are loaded only while the page is visible. |
| [`script.mopidy.melody`](script.mopidy.melody) – Melody | Remote control for a Mopidy server with [Mopidy-Melody](https://github.com/lukasheinz92/mopidy-melody): player, queue, library, search, Snapcast rooms; optionally a small player in the main menu of Estuary MOD V2. The server plays the music, not Kodi. Czech texts. Connected only while the player is visible. |

## Install (Kodi 19+)

1. **Settings → System → Add-ons → Unknown sources** → on.
2. **Settings → File manager → Add source** → `https://lukasheinz92.github.io/kodi-addons/` → name it `kodi-addons`.
3. **Add-ons → Install from zip file → kodi-addons → `repository.lukasheinz92-x.y.z.zip`**.
4. **Add-ons → Install from repository → lukasheinz92 Add-ons → Services → Guide Auto-Now → Install**.

Installed add-ons then update automatically (Settings → System → Add-ons → Updates).

## Guide Auto-Now

Kodi leaves the guide grid where it was, so after a night with the TV off it still shows yesterday. The service
checks every 30 s and re-opens the guide (via Home → guide, which positions it on "now") when:

- the TV guide (optionally also the radio guide) is the active window,
- nothing is playing,
- there was no input and no refresh for the configured number of minutes.

While a screensaver is active nothing happens (re-opening a window could wake it and, with CEC, the TV); instead the
guide is refreshed right when the screensaver is deactivated, if it became stale in the meantime.

Settings: *Enabled*, *Refresh after idle time (minutes)* (1–1440, default 10), *Also refresh the radio guide*.

## Sky Seer weather

Set *Server address* in the add-on settings, then choose the add-on in **Settings → Services → Weather**. Locations
come from the server (its first one is the default); switch between them on Kodi's weather screen. Kodi refreshes the
data every 30 minutes. When the server is unreachable, the last forecast stays on the screen.

## Calendar

Set the *Calendar server address* (the CalDAV address of the user, e.g. `https://radicale.example.com/john/`, or of one
calendar), *User name* and *Password* in the add-on settings; use an account that may only read. The password and the
downloaded events are stored unencrypted in the add-on's data folder. Then start it from **Add-ons → Program add-ons**.

- Arrows move the day, page up/down (or channel up/down) the month, OK goes to the agenda and then to the event detail.
- Hold OK (context menu): today, choose calendars, refresh, settings and, with the Estuary MOD V2 skin, *Add to the home menu*:
  the calendar then shows on the right side of the home screen while its menu item is selected. After a skin update open the
  calendar once to restore it.
- Repeating events with exceptions, whole-day and multi-day events and time zones are supported. A title starting with a
  coloured circle (🟡 🔵 🟤 ⚫ …) gives the event that colour; other emoji are left out, Kodi's fonts do not have them.

## Development

```
service.guide.autonow/      add-on (folder name == add-on id)
weather.skyseer/            add-on
repository.lukasheinz92/    Kodi repository add-on pointing at GitHub Pages
tools/build.py              builds _site/: zips, addons.xml(.md5), index.html listings
tests/                      unit tests (python -m unittest discover -s tests)
.github/workflows/          tests + build + deploy to GitHub Pages on push to main
```

- New add-on: add a top-level folder named after its id with an `addon.xml`; the build picks it up.
- Release: **bump `version` in the add-on's `addon.xml`** and push to `main`. Kodi only updates when the version
  increases.
