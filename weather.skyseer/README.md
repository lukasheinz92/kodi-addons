# Sky Seer

Weather provider for Kodi (`weather.skyseer`) that reads the forecast from your own Sky Seer server instead of a public
service.

> The Sky Seer server is not published yet. Without it, the add-on is useful only with a server that has the
> [same API](#server-api).

## Functions

- Current conditions, 24 hours and 8 days, sunrise and sunset, shown on the weather screen of Kodi and in the skin.
- All locations of the server; switch between them on the weather screen.
- Units of temperature and wind follow the region set in Kodi (wind in km/h, mph or m/s).
- English and Czech texts, by the language of Kodi.
- When the server is not available, the last forecast stays on the screen. Old data from the server are marked.
- No background service: Kodi starts it every 30 minutes and when the location changes.

Not provided: weather maps, alerts, UV index and dew point.

## Requirements

Kodi 19 or newer and a Sky Seer server reachable from Kodi.

## Installation

1. [Add the repository](../README.md#installation), then **Install from repository → lukasheinz92 Add-ons → Weather → Sky
   Seer**.
2. Set the server address (below).
3. **Settings → Services → Weather**: choose **Sky Seer** as the service for weather information.

## Configuration

| Setting | Example | Meaning |
|---|---|---|
| Server address | `https://sky-seer.example.com` | Address of the server; without `http://` or `https://`, `http://` is used |

Locations are managed on the server; its first location is the default one.

## Server API

| Request | Used for |
|---|---|
| `GET /api/locations` | `{"locations": [{"id", "name"}]}` |
| `GET /api/forecast?location=<id>&units=metric&lang=en` | `location`, `updated_at`, `stale`, `current`, `hourly`, `daily`, always in metric units |

The fields that are read are in [`logic.py`](resources/lib/logic.py), an example answer is in the
[tests](../tests/test_weather_skyseer.py).

## Troubleshooting

- **No weather after the installation:** check the address and that the service is chosen in **Settings → Services → Weather**,
  then restart Kodi.
- **The forecast does not change:** the server is not available. The log has `[weather.skyseer] attempt … failed` with the reason.

## License

[MIT](../LICENSE)
