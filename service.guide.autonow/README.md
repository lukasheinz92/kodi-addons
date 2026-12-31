# Guide Auto-Now

Kodi leaves the TV guide where you left it, so after a night with the TV off it still shows yesterday. This service
(`service.guide.autonow`) returns the guide to the current time.

## Functions

The guide is opened again (through the home screen, which moves it to "now") when all of this is true:

- the TV guide, optionally also the radio guide, is the open window,
- nothing is playing,
- there was no input for the set number of minutes.

It checks every 30 seconds. While a screensaver is active it does nothing, because opening a window could end the screensaver
and, with HDMI-CEC, turn the TV on. A guide that became old meanwhile is refreshed right after the screensaver ends.

## Requirements

Kodi 19 or newer and a PVR add-on with guide data.

## Installation

[Add the repository](../README.md#installation), then **Install from repository → lukasheinz92 Add-ons → Services → Guide
Auto-Now**. It works immediately, no configuration is needed.

## Configuration

| Setting | Default | Meaning |
|---|---|---|
| Enabled | on | Turns the refreshing on or off |
| Refresh after idle time (minutes) | 10 | Minutes without input, 1–1440 |
| Also refresh the radio guide | on | Does the same in the radio guide |

Changes apply immediately.

## Troubleshooting

- **The guide does not move:** something is playing (also in the background), or the idle time has not passed yet.
- Each refresh is in the Kodi log as `[service.guide.autonow] re-opening guide window`.

## License

[MIT](../LICENSE)
