# Melody

Remote control for a [Mopidy](https://mopidy.com) music server in Kodi (`script.mopidy.melody`). **The server plays the music, not Kodi**: it
sounds from the speakers of the server or of its [Snapcast](https://github.com/badaix/snapcast) rooms.

The texts of the player are in Czech.

## Functions

- **Player:** play, pause, previous, next, stop, seeking, volume, mute, shuffle, repeat (all or one), covers.
- **Fronta (queue):** play or remove a song, clear the queue.
- **Knihovna (library):** albums, artists, playlists and everything else the server offers.
- **Hledat (search):** all sources of the server at once; results appear as they arrive.
- **Místnosti (rooms):** volume, mute and source of each connected Snapcast client.
- Optional panel with a small player on the home screen (Estuary MOD V2).
- Connected to the server only while the player or the panel is visible, and 30 seconds after.

## Requirements

- Kodi 19 or newer.
- Mopidy with the extension [Mopidy-Melody](https://github.com/lukasheinz92/mopidy-melody), reachable from Kodi.
- For the rooms: a Snapcast server set up in Mopidy-Melody.

## Installation

[Add the repository](../README.md#installation), then **Install from repository → lukasheinz92 Add-ons → Program add-ons →
Melody**. On the first start it asks for the address of the server.

## Configuration

| Setting | Example | Meaning |
|---|---|---|
| Mopidy address | `http://mopidy:6680` | Address of Mopidy with its port; without `http://` or `https://`, `http://` is used |

There is no user name or password, because Mopidy has none. Keep the server in your own network. Music sources, search limits and Snapcast are
set on the server, see [Mopidy-Melody](https://github.com/lukasheinz92/mopidy-melody#configuration).

## Controls

| Button | Action |
|---|---|
| OK on a song | Plays it now and keeps the queue |
| OK on an album, artist, playlist or folder | Opens it; *Přehrát vše* replaces the queue with all its songs |
| OK on a room | Mutes or unmutes it |
| Left / Right on a room | Its volume |
| Left / Right on the seek bar | 10 seconds back or forward |
| Hold OK (context menu) or Info | Menu |
| Back | One level up in the library, from other lists to the tabs, then closes the player |
| Play, pause, stop, previous, next | Control the music while the player is open |
| Rewind / Fast forward | 30 seconds back or forward |

The menu of a song or an album has *Přehrát hned* (play now), *Přehrát jako další* (play next) and *Přidat do fronty* (add to the queue), the menu of
a room *Vybrat zdroj* (choose the source). It also has the settings and, with Estuary MOD V2, *Přidat do hlavního menu* (add to the
main menu), see [Panels on the home screen](../README.md#panels-on-the-home-screen).

The volume in the player is the one of Mopidy, common to all rooms. The volume buttons of the remote still change the volume
of Kodi.

### Commands for keymaps and skins

`NotifyAll(script.mopidy.melody,<command>)`, for example `NotifyAll(script.mopidy.melody,volume,-5)`:

| Command | Action |
|---|---|
| `open` | Opens the player |
| `open-queue`, `open-library`, `open-search`, `open-rooms` | Opens it at that place |
| `toggle`, `play`, `pause`, `stop`, `next`, `previous` | Playback |
| `seek,<seconds>`, `volume,<step>` | Relative change, may be negative |
| `mute`, `shuffle`, `repeat`, `clear` | Mute, shuffle, repeat (off → all → one), clear the queue |

All except `open…` work only while the add-on is connected, that is with the player or the panel visible.

## Troubleshooting

| Message | What to do |
|---|---|
| Mopidy není dostupné (not available) | Check the address, that Mopidy runs and that Mopidy-Melody is installed. It tries again every 5 seconds. |
| Server tuto skladbu neumí načíst (cannot load this song) | The source of the song refused it, for example a video that is not available. |
| Žádná místnost není připojená (no room connected) | No Snapcast client is connected to the server. |
| Nepodařilo se načíst (could not be loaded) in the rooms | Check the Snapcast settings of Mopidy-Melody. |

- **It plays, but there is no sound:** check the volume, the rooms and the audio output of the server; Kodi plays nothing.
- Details are in the Kodi log under `[script.mopidy.melody]`.

## License

[MIT](../LICENSE)
