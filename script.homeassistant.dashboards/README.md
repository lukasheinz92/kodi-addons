# Home Assistant Dashboards

Shows your Home Assistant dashboards in Kodi (`script.homeassistant.dashboards`) as one page in the colours and font of the
skin, without a web browser.

> Made for the author's own dashboards. It draws only the [cards listed below](#supported-cards), most of them custom cards that are not
> published. With other dashboards the page will be mostly empty. The texts on the page are in Czech.

## Functions

- One page put together from several dashboards; each temperature chart and pump is shown only once.
- Weather, temperature charts of the last 24 hours, thermostats by floor, pumps, lights, batteries and other states.
- Full-screen page, and an optional panel on the home screen (Estuary MOD V2).
- Loads data only while the page is visible: every 30 seconds in full screen, every minute in the panel.

It is **only for looking**: nothing in Home Assistant can be controlled or changed.

### Supported cards

| Card | Shown as |
|---|---|
| `tile` | A line with the state (left out with `hide_state`) |
| `heading` | Title of a floor; the charts and thermostats below it belong to it |
| `custom:sky-seer-card` | Current weather, hourly and daily forecast |
| `custom:teplota-card` | Temperature with a chart |
| `custom:topeni-card` | Thermostats, single or in groups |
| `custom:cerpadlo-card` | Pump and its running time today |
| `custom:ventily-card` | Overview of the valves |
| `custom:svetla-card` | Lights |
| `custom:baterie-card` | Batteries |

Other cards are left out. Of the `visibility` conditions only a screen `max-width` is evaluated.

## Requirements

- Kodi 19 or newer.
- Home Assistant reachable from Kodi, with dashboards edited in its user interface (not in YAML).

## Installation

[Add the repository](../README.md#installation), then **Install from repository → lukasheinz92 Add-ons → Program add-ons → Home
Assistant Dashboards**. On the first start it asks for the settings and then for the dashboards.

## Configuration

1. In Home Assistant create a **separate user without administrator rights** for Kodi.
2. Sign in as that user, open the profile → **Security → Long-lived access tokens → Create token** and copy it.
3. Fill in the settings of the add-on:

| Setting | Example | Meaning |
|---|---|---|
| Server address | `http://homeassistant.local:8123` | Address of Home Assistant; without `http://` or `https://`, `http://` is used |
| Access token | | The token from step 2 |
| Dashboards | `dashboard-home,dashboard-heating` | Addresses separated by commas; leave empty to choose from a list |

The token is stored unencrypted in `userdata/addon_data/script.homeassistant.dashboards/`. **It can control everything the user
can**, although this add-on only reads. If it leaks, delete it in the profile of that user.

The weather is loaded directly from the Sky Seer server given in the card, else from the one that provides the card to
Home Assistant. Kodi must be able to reach it.

## Controls

| Button | Action |
|---|---|
| OK, hold OK (context menu), Info | Menu |
| Back | Close |

The menu has *Vybrat dashboardy* (choose dashboards), *Nastavení doplňku* (settings) and, with Estuary MOD V2, *Přidat do hlavního
menu* (add to the main menu). More about the panel, also about updates of the skin:
[Panels on the home screen](../README.md#panels-on-the-home-screen).

## Troubleshooting

| Message | What to do |
|---|---|
| Home Assistant odmítl přístupový token (token refused) | Create a new token and enter it in the settings. |
| Bez spojení s Home Assistantem (no connection) | Check the address and the network; the reason is in the log. |
| Stiskněte OK a nastavte připojení (set the connection) | An address, a token or a dashboard is missing. |

Details are in the Kodi log under `[script.homeassistant.dashboards]`.

## License

[MIT](../LICENSE). The bundled fonts Roboto and Material Design Icons have their own licenses in
[`resources/fonts`](resources/fonts).
