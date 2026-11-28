"""Online track-title lookup for Vintage Audio CD Player.

Developed by Chris Gilland.
Pass 1: gnudb (CDDB protocol over HTTP).
Pass 2: MusicBrainz DiscID lookup.
Both use only the standard library, run in a background thread, use
short timeouts, and fail completely silently: no exceptions escape,
no user-visible error of any kind.
"""
import json
import threading
import urllib.parse
import urllib.request

try:
    from .discid import freedb_disc_id, freedb_query_args, musicbrainz_disc_id
except Exception:  # standalone import for tests
    from discid import freedb_disc_id, freedb_query_args, musicbrainz_disc_id

TIMEOUT = 5
USER_AGENT = "VintageAudioCDPlayer/1.0 (Chris Gilland)"
GNUDb_URL = "https://gnudb.gnudb.org/~cddb/cddb.cgi"
HELLO = "hello=anonymous+localhost+vintageAudioCDPlayer+0.1"


def _fetch(url, timeout=TIMEOUT):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", "replace")


def lookup_gnudb(toc):
    """Return {"artist","album","tracks":[titles]} or None."""
    try:
        disc_id, count, frames, disc_len = freedb_query_args(toc)
        cmd = "cddb query %s %d %s %d" % (
            disc_id, count, " ".join(str(f) for f in frames), disc_len)
        url = "%s?cmd=%s&%s&proto=6" % (
            GNUDb_URL, urllib.parse.quote(cmd), HELLO)
        body = _fetch(url)
        lines = [ln.strip() for ln in body.splitlines() if ln.strip()]
        if not lines:
            return None
        code = lines[0].split()[0]
        matches = []
        if code == "200":
            parts = lines[0].split(None, 3)
            if len(parts) < 3:
                return None
            matches = [(parts[1], parts[2])]
        elif code in ("210", "211"):
            for ln in lines[1:]:
                if ln == ".":
                    break
                parts = ln.split(None, 2)
                if len(parts) >= 2:
                    matches.append((parts[0], parts[1]))
        else:
            return None
        if len(matches) != 1:
            # Multiple or inexact/conflicting matches: treat as failure.
            return None
        category, found_id = matches[0]
        cmd = "cddb read %s %s" % (category, found_id)
        url = "%s?cmd=%s&%s&proto=6" % (
            GNUDb_URL, urllib.parse.quote(cmd), HELLO)
        body = _fetch(url)
        return parse_xmcd(body, count)
    except Exception:
        return None


def parse_xmcd(body, expected_tracks):
    try:
        artist, album = "", ""
        titles = {}
        for ln in body.splitlines():
            if ln.startswith("DTITLE="):
                value = ln[len("DTITLE="):].strip()
                if " / " in value:
                    artist, album = value.split(" / ", 1)
                else:
                    album = value
            elif ln.startswith("TTITLE"):
                rest = ln[len("TTITLE"):]
                idx, _, title = rest.partition("=")
                titles[int(idx)] = title.strip()
        if not titles:
            return None
        tracks = [titles.get(i, "") for i in range(expected_tracks)]
        if not any(tracks):
            return None
        return {"artist": artist, "album": album, "tracks": tracks,
                "source": "gnudb"}
    except Exception:
        return None


def lookup_musicbrainz(toc):
    """Return {"artist","album","tracks":[titles]} or None."""
    try:
        disc_id = musicbrainz_disc_id(toc)
        url = ("https://musicbrainz.org/ws/2/discid/%s"
               "?inc=recordings+artist-credits&fmt=json" % disc_id)
        body = _fetch(url)
        data = json.loads(body)
        releases = data.get("releases") or []
        for rel in releases:
            for medium in rel.get("media", []):
                tracks = medium.get("tracks") or []
                if len(tracks) != len(toc["tracks"]):
                    continue
                titles = [(t.get("title") or "") for t in tracks]
                if not any(titles):
                    continue
                artist = ""
                credits = rel.get("artist-credit") or []
                if credits:
                    artist = "".join(
                        (c.get("name", "") + c.get("joinphrase", ""))
                        for c in credits).strip()
                return {"artist": artist, "album": rel.get("title", ""),
                        "tracks": titles, "source": "musicbrainz"}
        return None
    except Exception:
        return None


def lookup_online_async(toc, store, on_result):
    """Run passes 1-2 in a background thread.

    on_result(result_or_None) is called exactly once. Cache is checked
    first and populated on success. Entirely silent on failure.
    """
    def worker():
        result = None
        try:
            key = None
            try:
                key = freedb_disc_id(toc) + "/" + musicbrainz_disc_id(toc)
            except Exception:
                key = None
            if store is not None and key:
                cached = store.cache_get(key)
                if cached:
                    on_result(cached)
                    return
            result = lookup_gnudb(toc)
            if result is None:
                result = lookup_musicbrainz(toc)
            if result is not None and store is not None and key:
                try:
                    store.cache_put(key, result)
                except Exception:
                    pass
        except Exception:
            result = None
        try:
            on_result(result)
        except Exception:
            pass

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    return thread
