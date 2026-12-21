# Push 3 tooling notes

Findings about reaching a Push 3 standalone from a computer: its web service (push.local), live13cli on the Push, and the hands-off update loop. Measured with the owner's Push 3 on software 13.0b32 and a Windows laptop, 2026-12-20, unless a line says otherwise. Commands are run from this repo (`python push3.py ...`, `live13cli/live13cli.exe ...`).

## live13cli

How to set it up and use it, on Windows and on a Push 3 standalone: `live13cli/README.md`, sections "Windows" and "Push 3 standalone". Only what that README does not say is here.

- On the Push, Live13CLI took Control Surface slot 0; the Push itself is slot 6 (`live_app control_surfaces 6`, type `Push3`).
- cardamien ran his own, unpublished variant on a Push 3 (13.0b26): TCP port 9874 and an address allowlist file. Ours uses a key instead (port 47013). The key still crosses the Wi-Fi in clear text; the fix (a handshake that never sends it) is [live13cli issue #1](https://github.com/AchimKern/live13cli/issues/1).

## Logs on the Push, through the web service

Same pairing key as `push3.py` (header `Ableton-Challenge-Response-Token`):

- Live's own log: `GET /api/v1/bundle-logs` is a zip with `Log.txt`, `Push3.log` (Push's own Python errors), `launcher.log`, `PushWebServiceCli.log` (every upload and delete), preferences and syslogs, in under a second.
- Live13CLI's own logs on the Push: `python push3.py read "User Library/Remote Scripts/Live13CLI/state/events.log"` (and `errors.log`).

## Seeing the Push screen from the laptop (checked on Push 13.0b32, standalone, 2026-12-20)

- Tool: `python push3.py screenshot [file.png]` saves the Push screen as a 960 x 160 PNG (default: the temp folder). Push standalone, same Wi-Fi, no SSH.
- Pair once: `push3.py pair` makes the Push show a six-digit code on its screen (don't press anything, or it goes away); `push3.py pair <code>` sends it. The key is kept in `%APPDATA%\push3-tools\push-web-token`, never in the project.
- How the Push does it (the same as its own update page at `http://push.local/update`): `POST /api/v1/challenge` shows the code; `POST /api/v1/challenge-response` with `{ "secret": "<code>" }` answers `{"token": ...}` and sets the cookie `Ableton-Challenge-Response-Token` (valid about a year). A wrong code answers 401 with `X-Retries-Left`; after the last try the Push refuses for a while. `GET /api/v1/screenshot` with that cookie returns the PNG. Without it every `/api/v1` route answers 401 "Unset credentials"; `/` answers 404.

## Updating the device on the Push without touching it (checked on Push 13.0b32, 2026-12-20)

About 2 s from changed files to the device running again, the Push left alone:

1. `python push3.py replace "User Library/My Device" <device>.amxd <scripts>.js` (0.7 s): the folder on the Push then holds exactly these files.
2. `LIVE13CLI_SOCK="$APPDATA/live13cli/push-key" live13cli/live13cli.exe load "user_library/My Device/MyDevice" --track "live_set tracks N" --replace "live_set tracks N devices M"` (0.7 s). It printed "no new device on the track" although the device was replaced: the device's `session-log.txt` shows the new start.
3. `push3.py read "User Library/My Device/session-log.txt"` and `push3.py screenshot` to check.

The Push's file routes (same pairing key, header `Ableton-Challenge-Response-Token`), found by trying with a test file in the User Library:
- `GET files/<path>`: a folder answers a JSON listing, a file its content. The listing gives each entry's `path`, `size` and `lastModifiedDateTime` (the time it arrived on the Push, to the second; checked 2026-12-21). Enough to see what changed without downloading anything.
- `POST files/<folder>` with multipart/form-data, one `file` field per file: uploads into an existing folder; a file name `sub/name` creates the folder `sub`. An existing file is never overwritten ("already exists", 400): delete first. A raw body is refused; `PUT` answers 404.
- `DELETE files/<path>`: removes a file or a whole folder.
- `push3.py replace` only touches folders inside `User Library/`, never the User Library itself.
- A changed Live13CLI script still needs a Push restart by hand: Live reads Remote Scripts only at start.

## Reaching the Push by name (Windows, Push 13.0b32, 2026-12-21)

- `push.local` names both an IPv4 address (192.168.2.226 on the owner's Wi-Fi) and an IPv6 one. Connections to the IPv6 one sometimes timed out, and now and then the name did not resolve at all for a few seconds.
- So both tools look the name up for IPv4 only and ask again up to four times, a second apart: `push3_tools/push_address.py` for `push3.py`, `dialIPv4` in the live13cli fork for a key file that names a host. The Push's web service answers by address as well as by name.
- Four tries were once not enough (2026-12-21). `push3.py` now remembers the last address it found (`%APPDATA%/push3-tools/push-address.json`) and uses it when the name stays unresolved. live13cli does not yet: there, put the address instead of `push.local` in the key file if the name keeps failing.
