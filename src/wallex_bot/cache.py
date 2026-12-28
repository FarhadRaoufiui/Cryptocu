"""Small in-memory TTL cache used by the web routes (per process; resets on restart)."""
import time


def now():
    """Clock used by every cache. Tests patch this to simulate time passing."""
    return time.time()


class TTLCache:
    """Maps keys to values that expire `ttl` seconds after they were stored.

    Stored values must not be None: `get` returns None for a miss.
    """

    def __init__(self, ttl):
        self.ttl = ttl
        self._items = {}  # key -> (value, stored_at, ttl)

    def get(self, key):
        item = self._items.get(key)
        if item is None:
            return None
        value, at, ttl = item
        if now() - at > ttl:
            del self._items[key]
            return None
        return value

    def set(self, key, value, ttl=None):
        self._items[key] = (value, now(), self.ttl if ttl is None else ttl)

    def remaining(self, key):
        """Seconds until `key` expires, or None if it is not cached."""
        item = self._items.get(key)
        return None if item is None else item[2] - (now() - item[1])

    def get_or_load(self, key, loader):
        value = self.get(key)
        if value is None:
            value = loader()
            self.set(key, value)
        return value

    def clear(self):
        self._items.clear()
