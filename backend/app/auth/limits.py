from collections import OrderedDict
from threading import Lock
from time import monotonic

from fastapi import HTTPException


class LoginLimiter:
    """Ten submissions per peer per fixed minute. Bound memory even at capacity."""

    def __init__(self):
        self.windows = OrderedDict()
        self.lock = Lock()

    def check(self, peer: str):
        with self.lock:
            now = monotonic()
            while self.windows and next(iter(self.windows.values()))[0] <= now:
                self.windows.popitem(last=False)
            expires, count = self.windows.get(peer, (now + 60, 0))
            if count >= 10 or (count == 0 and len(self.windows) >= 4096):
                raise HTTPException(429, "Too many login attempts", headers={"Retry-After": "60"})
            self.windows[peer] = (expires, count + 1)
