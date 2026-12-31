# Calendar

Read-only calendar for Kodi (`script.calendar.caldav`): a month view with an agenda, from any CalDAV server with a user
name and password, such as [Radicale](https://radicale.org).

## Functions

- Month grid with the events of each day, the agenda from the selected day on, and the detail of an event (time, place, description,
  calendar).
- Several calendars in their own colours; each can be hidden.
- Repeating events with exceptions, whole-day and multi-day events, time zones.
- A title starting with a coloured circle or square (🟡 🔵 🟤 ⚫ …) gives the event that colour. Other emoji are left out, the
  fonts of Kodi do not have them.
- Works offline with the last downloaded data.
- Optional panel on the home screen (Estuary MOD V2).
- English and Czech, by the language of Kodi. The week starts on Monday.

It **never writes** to the server and has no reminders.

## Requirements

- Kodi 19 or newer.
- A CalDAV server with user name and password (HTTP Basic). Servers that need another sign-in, such as Google Calendar, do not work.

## Installation

[Add the repository](../README.md#installation), then **Install from repository → lukasheinz92 Add-ons → Program add-ons →
Calendar**. On the first start it asks for the settings.

## Configuration

| Setting | Example | Meaning |
|---|---|---|
| Calendar server address | `https://radicale.example.com/john/` | CalDAV address of the user or of one calendar; without `http://` or `https://`, `https://` is used |
| User name | `kodi` | |
| Password | | |

Best practice: a separate account that may only read. The password and the downloaded events are stored unencrypted in
`userdata/addon_data/script.calendar.caldav/`. Use HTTPS outside your own network. Redirects are not followed, so
enter the final address.

## Controls

| Button | In the month | In the agenda |
|---|---|---|
| Arrows | Move the day | Move in the list |
| Page up/down, channel up/down, previous/next | Move the month | – |
| OK | Go to the agenda | Event detail |
| Back | Close | Back to the month |
| Hold OK (context menu) or Info | Menu | Menu |

The menu has *Today*, *Calendars* (which ones are shown), *Refresh*, *Settings* and, with Estuary MOD V2, *Add to the home menu*.

### Panel on the home screen

It shows the month and the next events while its menu item is selected. Up in the first week and Down in the last one
change the month, OK opens the day. More, also about updates of the skin: [Panels on the home screen](../README.md#panels-on-the-home-screen).

## When data are downloaded

- In the window: when it opens, then every 15 minutes, and when you go to a month that is not downloaded yet.
- In the panel: when it is loaded and the data are older than about 50 minutes (checked every hour).

Two months back and about a year ahead are downloaded. There is no background service.

## Troubleshooting

| Message | What to do |
|---|---|
| Server unavailable | Check the address and the network. The last data stay on the screen with the time of their download. |
| Wrong user name or password | Check both in the settings, and that the account may read the calendar. |
| No calendars at this address | Enter the address of the user, not of the web page of the server. |

Details are in the Kodi log under `[script.calendar.caldav]`. If the panel shows no events after an update of the add-on,
restart Kodi.

## Opening it from a keymap or a skin

`RunScript(script.calendar.caldav)`, or on a day: `RunScript(script.calendar.caldav,date=2026-12-24)`. `RunAddon` does not work
for this add-on.

## License

[MIT](../LICENSE)
