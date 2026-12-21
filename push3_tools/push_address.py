"""Where the Push is on the Wi-Fi: the IPv4 address behind its name (push.local).

Found on Windows, 2026-12-21: push.local also names an IPv6 address that sometimes does not answer, and now
and then the name does not resolve for a few seconds. So the tools ask for IPv4 only, and ask again a few
times. Each address found is remembered (AddressMemory, in the user's settings folder); when the name stays
unresolved, the last address found is used instead of giving up.
"""

from __future__ import annotations

import json
import os
import socket
import time
from pathlib import Path
from typing import Callable

TRIES = 4
PAUSE_S = 1.0

Lookup = Callable[..., list]


class PushNotFound(Exception):
    pass


class AddressMemory:
    """The last IPv4 address found for each name, in a small JSON file; never raises (it only helps)."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or default_memory_path()

    def get(self, name: str) -> str | None:
        return self._read().get(name)

    def put(self, name: str, address: str) -> None:
        known = self._read()
        if known.get(name) == address:
            return
        known[name] = address
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(known), encoding="utf-8")
        except OSError:
            pass

    def _read(self) -> dict:
        """What the file holds; {} when it is missing or damaged, so the next put writes it fresh."""
        try:
            known = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return known if isinstance(known, dict) else {}


def default_memory_path() -> Path:
    base = os.environ.get("APPDATA") or os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "push3-tools" / "push-address.json"


def ipv4_of(name: str, lookup: Lookup = socket.getaddrinfo, sleep: Callable[[float], None] = time.sleep,
            tries: int = TRIES, memory: AddressMemory | None = None) -> str:
    """The IPv4 address of `name`; a name that already is an address comes back as it is. When the name does
    not resolve, the last address found for it."""
    memory = memory or AddressMemory()
    last: OSError | None = None
    for attempt in range(tries):
        if attempt:
            sleep(PAUSE_S)
        try:
            found = lookup(name, None, socket.AF_INET, socket.SOCK_STREAM)
        except OSError as e:
            last = e
            continue
        if found:
            address = found[0][4][0]
            if address != name:
                memory.put(name, address)
            return address
    known = memory.get(name)
    if known:
        return known
    raise PushNotFound(f"cannot find {name} on the network ({last}); is the Push on and on the same Wi-Fi?")
