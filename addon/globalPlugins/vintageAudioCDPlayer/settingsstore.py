"""Settings and metadata cache storage for Vintage Audio CD Player.

Developed by Chris Gilland.
Stores one JSON file: vintageAudioCDPlayer.json in the NVDA config
path when available, else beside this module.
"""
import json
import os

_DEFAULTS = {"drive": None, "lookupOnline": True, "theme": "Black",
             "volume": 80, "cache": {}}


def config_path():
    try:
        import globalVars
        base = globalVars.appArgs.configPath
        if base:
            return os.path.join(base, "vintageAudioCDPlayer.json")
    except Exception:
        pass
    return os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "vintageAudioCDPlayer.json")


class Store:
    def __init__(self, path=None):
        self.path = path or config_path()
        self.data = dict(_DEFAULTS)
        self.data["cache"] = {}
        self.load()

    def load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                loaded = json.load(fh)
            if isinstance(loaded, dict):
                self.data.update(loaded)
        except Exception:
            pass

    def save(self):
        try:
            folder = os.path.dirname(self.path)
            if folder and not os.path.isdir(folder):
                os.makedirs(folder)
            with open(self.path, "w", encoding="utf-8") as fh:
                json.dump(self.data, fh)
        except Exception:
            pass

    def get(self, key, default=None):
        return self.data.get(key, _DEFAULTS.get(key, default))

    def set(self, key, value):
        self.data[key] = value

    def cache_get(self, key):
        return self.data.get("cache", {}).get(key)

    def cache_put(self, key, value):
        self.data.setdefault("cache", {})[key] = value
        self.save()
