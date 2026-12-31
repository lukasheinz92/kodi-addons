# kodi-addons

[![Test and publish](https://github.com/lukasheinz92/kodi-addons/actions/workflows/publish.yml/badge.svg)](https://github.com/lukasheinz92/kodi-addons/actions/workflows/publish.yml)

Kodi add-ons by lukasheinz92, published as a Kodi repository with automatic updates:
<https://lukasheinz92.github.io/kodi-addons/>

> Personal hobby projects, built for one home setup (Kodi 21 on LibreELEC, skin Estuary MOD V2) and shared as they are,
> without warranty or support.

## Add-ons

| Add-on | What it does | Needs | Language |
|---|---|---|---|
| [Guide Auto-Now](service.guide.autonow) | Returns an idle TV guide to the current time | A PVR add-on with a TV guide | English |
| [Sky Seer](weather.skyseer) | Weather for Kodi from a self-hosted server | A Sky Seer server | English, Czech |
| [Calendar](script.calendar.caldav) | Read-only month view and agenda | A CalDAV server, e.g. Radicale | English, Czech |
| [Home Assistant Dashboards](script.homeassistant.dashboards) | One read-only page made from your dashboards | Home Assistant with supported cards | Czech (settings also English) |
| [Melody](script.mopidy.melody) | Remote control for a Mopidy music server | Mopidy with [Mopidy-Melody](https://github.com/lukasheinz92/mopidy-melody) | Czech (settings also English) |
| [lukasheinz92 Add-ons](repository.lukasheinz92) | The repository itself, provides installation and updates | – | English |

The README of each add-on describes its functions, configuration and troubleshooting.

## Installation

Requires Kodi 19 or newer.

1. **Settings → System → Add-ons → Unknown sources**: turn on.
2. **Settings → File manager → Add source**: enter `https://lukasheinz92.github.io/kodi-addons/` and name it `kodi-addons`.
3. **Settings → Add-ons → Install from zip file → kodi-addons**: choose `repository.lukasheinz92-x.y.z.zip`.
4. **Settings → Add-ons → Install from repository → lukasheinz92 Add-ons**: choose a category, then the add-on → **Install**.

| Category | Add-ons |
|---|---|
| Program add-ons | Calendar, Home Assistant Dashboards, Melody |
| Services | Guide Auto-Now |
| Weather | Sky Seer |

Kodi installs the libraries the add-ons need from its official repository.

## Configuration

**Settings → Add-ons → My add-ons →** (category) **→** (add-on) **→ Configure.** What to fill in is in the README of the add-on.

Kodi stores the settings, including passwords and access tokens, **unencrypted** in `userdata/addon_data/<add-on id>/`.
Use separate accounts with as few rights as possible.

### Panels on the home screen

Calendar, Home Assistant Dashboards and Melody can add an item to the main menu of the skin **Estuary MOD V2**; their panel
is then shown next to the selected item. Open the add-on, open the context menu (hold OK, or `C` on a keyboard) and choose *Add to
the home menu* (*Přidat do hlavního menu*). With other skins, or before the main menu of the skin was edited and saved for the first
time, the choice is not offered; everything else works.

This changes files of the skin (`Home.xml`, `Includes.xml`) and its saved menu. An update of the skin removes the
panel: open the Calendar or the Home Assistant page once to put it back; Melody does it by itself when Kodi starts.

## Updating and removing

- **Update:** automatic with **Settings → System → Add-ons → Updates → Install updates automatically**. To check
  now: open the repository, context menu → **Check for updates**.
- **Remove:** if the add-on is in the main menu, first take it out with *Remove from the home menu* (*Odebrat z hlavního menu*) in its context
  menu, then uninstall it in **My add-ons**. Kodi asks whether to delete the settings too.

## Troubleshooting

- **"Could not connect to repository"** although the address opens in a browser: restart Kodi.
- **An add-on does not work:** look for its id (e.g. `weather.skyseer`) in the
  [Kodi log](https://kodi.wiki/view/Log_file).
- **Reporting a problem:** open an [issue](https://github.com/lukasheinz92/kodi-addons/issues) with the versions of Kodi and of the
  add-on and the matching lines of the log. Remove addresses, names and passwords from it first.

## Development

```
<add-on id>/                one add-on, the folder name must equal its id
repository.lukasheinz92/    the repository add-on, points at GitHub Pages
tools/build.py              builds _site/: zips, addons.xml(.md5), index.html listings
tools/*_skin.py             generate the window XML and pictures of the add-ons; edit these, not the XML
tests/                      unit tests, they run without Kodi
.github/workflows/          tests, build and deployment to GitHub Pages on every push to main
```

```sh
pip install python-dateutil tzdata pillow
python -m unittest discover -s tests
python tools/build.py        # writes _site/
```

- **Release:** raise `version` and update `<news>` in the `addon.xml` of the add-on, then push to `main`. Kodi updates only to
  a higher version.
- **New add-on:** a top-level folder named after its id with an `addon.xml` and a `README.md`; the build finds it by itself.

## License

[MIT](LICENSE). The fonts bundled with Home Assistant Dashboards have [their own licenses](script.homeassistant.dashboards/resources/fonts).
