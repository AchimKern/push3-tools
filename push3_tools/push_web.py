"""Talk to the Push 3's own web service (the one behind push.local): pair once, then take screenshots and
move files.

    python push3.py pair            ask the Push to show a pairing code
    python push3.py pair 123456     send the code; the Push answers with a key
    python push3.py screenshot [file.png]
    python push3.py read "User Library/My Device/session-log.txt" [file]
    python push3.py replace "User Library/My Device" MyDevice.amxd *.js
    python push3.py remove "User Library/Remote Scripts/Old Script"

`replace` makes a folder on the Push hold exactly the given files: it deletes the folder, then uploads the
files into it (the Push never overwrites a file). `remove` deletes a folder. Both only touch folders inside
the User Library. Push paths are as Live's browser shows them under Places > Push: "User Library/...", "Sets/...".

The key is kept in the user's settings folder (Windows: %APPDATA%/push3-tools/push-web-token), never in the
project. Push sends it as the header (and cookie) Ableton-Challenge-Response-Token; it lasted about a year on
13.0b32. A wrong code costs one of a few tries (the Push says how many are left), so type it carefully.
Only the standard library is used, so it runs with any Python 3.10+.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Callable

from .push_address import PushNotFound, ipv4_of

COOKIE = "Ableton-Challenge-Response-Token"   # the header (and cookie) that carries the key
DEFAULT_HOST = "push.local"
TIMEOUT_S = 60   # an upload of a few MB takes seconds: the Push receives at about 2 MB/s
REPLACEABLE = "User Library/"   # replace and remove only work below this folder


class PushWebError(Exception):
    """The Push said no, or could not be reached; the message says what to do."""


class TokenStore:
    """The pairing key, in one file in the user's settings folder."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or default_token_path()

    def read(self) -> str | None:
        try:
            return self.path.read_text(encoding="utf-8").strip() or None
        except FileNotFoundError:
            return None

    def write(self, token: str) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(token + "\n", encoding="utf-8")


# send(method, url, body, headers) -> (status, headers, body): the one place that touches the network.
Send = Callable[[str, str, bytes | None, dict], tuple[int, dict, bytes]]


class PushWeb:
    """The Push's web service: pairing, screenshots and files. Everything goes through `send`, so tests need
    no Push."""

    def __init__(self, host: str = DEFAULT_HOST, store: TokenStore | None = None, send: Send | None = None) -> None:
        self.base = f"http://{host}/api/v1"
        self.store = store or TokenStore()
        self._send = send or http_send

    def request_code(self) -> None:
        """Ask the Push to show a six-digit code on its screen."""
        status, _, body = self._send("POST", f"{self.base}/challenge", b"", {})
        if status != 200:
            raise PushWebError(f"the Push did not show a code (HTTP {status}): {body[:200]!r}")

    def pair(self, code: str) -> None:
        """Send the code shown on the Push and keep the key it answers with."""
        body = json.dumps({"secret": code.strip()}).encode()
        status, headers, answer = self._send("POST", f"{self.base}/challenge-response", body, {})
        if status == 401:
            left = headers.get("X-Retries-Left", "?")
            raise PushWebError(f"wrong code; {left} tries left. Run 'pair' for a new code.")
        if status != 200:
            raise PushWebError(f"pairing refused (HTTP {status}); wait a while, then run 'pair' again")
        token = json.loads(answer or b"{}").get("token")
        if not token:
            raise PushWebError("the Push accepted the code but sent no key")
        self.store.write(token)

    def screenshot(self) -> bytes:
        """The Push screen now, as a 960 x 160 PNG."""
        status, body = self._ask("GET", "screenshot")
        if status != 200 or not body.startswith(b"\x89PNG"):
            raise PushWebError(f"no screenshot (HTTP {status}): {body[:200]!r}")
        return body

    def read(self, push_path: str) -> bytes:
        """A file on the Push, for example "User Library/My Device/session-log.txt"."""
        status, body = self._ask("GET", files_url(push_path))
        if status != 200:
            raise PushWebError(f"cannot read {push_path} (HTTP {status}): {body[:200]!r}")
        return body

    def replace(self, push_folder: str, files: list[Path]) -> None:
        """Make `push_folder` hold exactly `files` (flat, by their names): delete it, then upload them.
        Everything else in the folder goes, also files the device wrote there itself (a log)."""
        folder = user_library_folder(push_folder)
        names = [f.name for f in files]
        if not files or len(set(names)) != len(names):
            raise PushWebError("give at least one file, and no two with the same name")
        parent, name = folder.rsplit("/", 1)
        self.remove(folder)
        # One request for all files; "<folder>/<file>" as the file name makes the Push create the folder.
        body, content_type = multipart([(f"{name}/{f.name}", f.read_bytes()) for f in files])
        status, answer = self._ask("POST", files_url(parent), body, {"Content-Type": content_type})
        if status != 200:
            raise PushWebError(f"upload to {folder} failed (HTTP {status}): {answer[:300]!r}. The folder on the "
                               "Push was already deleted: run replace again")

    def remove(self, push_folder: str) -> bool:
        """Delete a folder inside the User Library with all it holds. False when it was not there."""
        folder = user_library_folder(push_folder)
        status, body = self._ask("DELETE", files_url(folder))
        if status == 404 or (status == 400 and b"does not exist" in body):   # the Push answers 400
            return False
        if status != 200:
            raise PushWebError(f"cannot delete {folder} (HTTP {status}): {body[:200]!r}")
        return True

    def _ask(self, method: str, route: str, body: bytes | None = None, headers: dict | None = None) -> tuple[int, bytes]:
        token = self.store.read()
        if not token:
            raise PushWebError("not paired yet: run 'pair', then 'pair <code>'")
        status, _, answer = self._send(method, f"{self.base}/{route}", body, {**(headers or {}), COOKIE: token})
        if status == 401:
            raise PushWebError("the Push no longer accepts the key: run 'pair' again")
        return status, answer


def push_parts(push_path: str) -> list[str]:
    """The parts of a path on the Push. Refuses "." and ".." and empty parts, so no route can climb out of
    the folder it names (a DELETE of "User Library/.." would reach every Set)."""
    parts = push_path.strip("/").split("/")
    if any(p in ("", ".", "..") or "\\" in p for p in parts):
        raise PushWebError(f"not a plain path on the Push: {push_path!r}")
    return parts


def user_library_folder(push_folder: str) -> str:
    """The folder as one plain path, if it lies inside the User Library: the only place replace and remove
    may change, so a typo can never delete a Set or the whole library."""
    folder = "/".join(push_parts(push_folder))
    if not folder.startswith(REPLACEABLE) or folder == REPLACEABLE.rstrip("/"):
        raise PushWebError(f"only a folder inside {REPLACEABLE!r} can be changed, not {push_folder!r}")
    return folder


def files_url(push_path: str) -> str:
    """The files route for a path as Live's browser shows it: each part URL-encoded."""
    return "files/" + "/".join(urllib.parse.quote(part) for part in push_parts(push_path))


def multipart(files: list[tuple[str, bytes]]) -> tuple[bytes, str]:
    """A multipart/form-data body with one "file" field per (file name, content), and its content type."""
    boundary = uuid.uuid4().hex
    out = bytearray()
    for name, data in files:
        out += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{name}\"\r\n"
                "Content-Type: application/octet-stream\r\n\r\n").encode()
        out += data + b"\r\n"
    out += f"--{boundary}--\r\n".encode()
    return bytes(out), f"multipart/form-data; boundary={boundary}"


def default_token_path() -> Path:
    base = os.environ.get("APPDATA") or os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "push3-tools" / "push-web-token"


def http_send(method: str, url: str, body: bytes | None, headers: dict) -> tuple[int, dict, bytes]:
    request = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
            return response.status, dict(response.headers), response.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()
    except (urllib.error.URLError, OSError) as e:
        raise PushWebError(f"cannot reach the Push ({e}); is it on, standalone, on the same Wi-Fi?") from e


def main(argv: list[str]) -> int:
    try:
        # PUSH_HOST names another Push; by default push.local, by its IPv4 address (see push_address).
        web = PushWeb(host=ipv4_of(os.environ.get("PUSH_HOST", DEFAULT_HOST)))
        if argv[:1] == ["pair"] and len(argv) == 1:
            web.request_code()
            print("The Push shows a code now. Run: pair <code>")
        elif argv[:1] == ["pair"] and len(argv) == 2:
            web.pair(argv[1])
            print(f"Paired. Key kept in {web.store.path}")
        elif argv[:1] == ["read"] and len(argv) in (2, 3):
            data = web.read(argv[1])
            if len(argv) == 3:
                Path(argv[2]).write_bytes(data)
            else:
                sys.stdout.buffer.write(data)
        elif argv[:1] == ["replace"] and len(argv) >= 3:
            files = [Path(a) for a in argv[2:]]
            missing = [str(f) for f in files if not f.is_file()]
            if missing:
                raise PushWebError(f"not a file: {', '.join(missing)}")
            web.replace(argv[1], files)
            print(f"{argv[1]} on the Push now holds {len(files)} files")
        elif argv[:1] == ["remove"] and len(argv) == 2:
            print(f"{argv[1]} removed" if web.remove(argv[1]) else f"{argv[1]} was not on the Push")
        elif argv[:1] == ["screenshot"] and len(argv) <= 2:
            out = Path(argv[1]) if len(argv) == 2 else Path(tempfile.gettempdir()) / f"push-{time.strftime('%Y%m%d-%H%M%S')}.png"
            out.write_bytes(web.screenshot())
            print(out)
        else:
            print(__doc__)
            return 2
    except (PushWebError, PushNotFound) as e:
        print(f"push_web: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
