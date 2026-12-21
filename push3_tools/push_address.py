"""Where the Push is on the Wi-Fi: the IPv4 address behind its name (push.local).

Found on Windows, 2026-12-21: push.local also names an IPv6 address that sometimes does not answer, and now
and then the name does not resolve for a few seconds. So the tools ask for IPv4 only, and ask again a few
times before giving up.
"""

from __future__ import annotations

import socket
import time
from typing import Callable

TRIES = 4
PAUSE_S = 1.0

Lookup = Callable[..., list]


class PushNotFound(Exception):
    pass


def ipv4_of(name: str, lookup: Lookup = socket.getaddrinfo, sleep: Callable[[float], None] = time.sleep,
            tries: int = TRIES) -> str:
    """The IPv4 address of `name`; a name that already is an address comes back as it is."""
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
            return found[0][4][0]
    raise PushNotFound(f"cannot find {name} on the network ({last}); is the Push on and on the same Wi-Fi?")
