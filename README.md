# push3-tools

Tools for developing on an Ableton Push 3 **standalone** from a computer on the same Wi-Fi: see its screen, read
its logs, put files on it, and drive the Live running on it. No SSH, nothing installed on the Push but one
Remote Script. Made for Sample Pusher; usable for any Push 3 project.

| Part | Does | Language |
|---|---|---|
| `push3.py` | the Push's own web service (push.local): pairing, screenshots, reading and replacing files | Python 3.10+, standard library only |
| `live13cli/` | Live on the Push (or on this computer): tracks, clips, the browser, loading devices | Go + a Python Remote Script; a fork of [cardamien/live13cli](https://github.com/cardamien/live13cli) with Windows and Push 3 network support |

## Set up

```bash
git clone --recursive <this repo>
cd live13cli && go build -o live13cli.exe . && cd ..   # live13cli on macOS: -o live13cli
python push3.py pair            # the Push shows a six-digit code
python push3.py pair <code>     # the key is kept in your settings folder, never in a repo
```

live13cli on the Push needs its Remote Script there once: `live13cli/README.md`, "Push 3 standalone".

## Use

```bash
python push3.py screenshot                                  # the Push screen, saved as a PNG
python push3.py read "User Library/My Device/session-log.txt"
python push3.py replace "User Library/My Device" MyDevice.amxd *.js
python push3.py remove "User Library/Remote Scripts/Old Script"
LIVE13CLI_SOCK="$APPDATA/live13cli/push-key" live13cli/live13cli.exe ping
```

Update a Max for Live device on the Push in about 2 s, hands off: `replace` its folder, then
`live13cli load ... --replace ...`. Steps and everything found about the Push's web service: `docs/notes.md`.
Planned: a sync tool for sample folders, `docs/sync-plan.md`.

## Tests

```bash
python -m unittest discover -s tests -t .
cd live13cli && go test ./... && python -m unittest discover -s remote_script/tests
```

## Where things go

- A tool for working on a Push 3 goes here, in Python, unless it belongs in live13cli.
- live13cli stays close to cardamien's original: only changes that would make sense to him go there
  (Windows, the network setup). Pull his updates with `git -C live13cli pull upstream main`.
- Project code (devices, a project's own Remote Scripts) never goes here.
