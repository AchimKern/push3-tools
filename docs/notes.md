# Push 3 tooling notes

Findings about reaching a Push 3 standalone from a computer: its web service (push.local), live13cli on the Push, and the hands-off update loop. Measured with the owner's Push 3 on software 13.0b32 and a Windows laptop, 2026-12-20, unless a line says otherwise. Commands are run from this repo (`python push3.py ...`, `live13cli/live13cli.exe ...`).

## live13cli

- **live13cli** (cardamien): drives a running Live 13 set from the terminal through a remote script. macOS only as published (Unix socket, Go client). The author ran a modified copy on a Push 3 standalone: TCP port 9874, an address allowlist file beside the script. That variant is not published.
- **live13cli on Windows (our fork, 2026-12-20):** `live13cli` is a git submodule pointing at the owner's fork (github.com/AchimKern/live13cli; cardamien's original is its `upstream` remote). Windows route: the script listens on `127.0.0.1` with a free port at each start and requires the key from `%APPDATA%\live13cli\key` (address and key); the Go client reads it. Python and Go tests pass on Windows. Works against Live 13.0 beta (13.0b32) on the laptop: `ping`, `children live_set --prop tracks`, `browse`, `log tail`, and `restart` (closes Live like its X button, so unsaved changes are never dropped without `--discard`; about 8 s). Not yet tried on the Push.
  - Set up on a fresh clone (Git Bash): `git submodule update --init`, then in `tools/live13cli`: `go build -o live13cli.exe .` and `./install.sh --link` (Live's Remote Scripts folder then points at this checkout, so a change needs only `./live13cli.exe restart`), restart Live, pick Live13CLI in an empty Control Surface slot.
- **live13cli on the Push (2026-12-20, Push 13.0b32):** the same script listens on the Wi-Fi when a `network.json` (port 47013, key) sits beside it. In `live13cli`: `./install.sh --push "<folder>"` writes `<folder>/Live13CLI` and the laptop's `%APPDATA%\live13cli\push-key`; copy `Live13CLI` into the Push's `User Library/Remote Scripts`, restart the Push, pick Live13CLI in a Control Surface slot (slot 0; the Push itself is slot 6). Then `LIVE13CLI_SOCK="$APPDATA/live13cli/push-key" ./live13cli.exe ping`. Live on the Push reports 13.0.0 and Python 3.14.5. The key crosses the Wi-Fi unencrypted. Details: the fork's README, "Push 3 standalone".
  - The script's own logs on the Push are in `Remote Scripts/Live13CLI/state/` (`events.log`, `errors.log`). Read them through the web service: `GET /api/v1/files/User%20Library/Remote%20Scripts/Live13CLI/state/events.log` with the header `Ableton-Challenge-Response-Token: <key from push_web>`; a folder answers a JSON listing.
  - Live's own log on the Push: `GET /api/v1/bundle-logs` (same header) is a zip with `Log.txt`, `Push3.log` (Push's own Python errors), `launcher.log`, `PushWebServiceCli.log`, preferences and syslogs, in under a second.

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
- `GET files/<path>`: a folder answers a JSON listing, a file its content.
- `POST files/<folder>` with multipart/form-data, one `file` field per file: uploads into an existing folder; a file name `sub/name` creates the folder `sub`. An existing file is never overwritten ("already exists", 400): delete first. A raw body is refused; `PUT` answers 404.
- `DELETE files/<path>`: removes a file or a whole folder.
- `push3.py replace` only touches folders inside `User Library/`, never the User Library itself.
- A changed Live13CLI script still needs a Push restart by hand: Live reads Remote Scripts only at start.
