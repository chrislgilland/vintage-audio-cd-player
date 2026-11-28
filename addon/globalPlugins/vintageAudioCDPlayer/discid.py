"""Disc ID computations for Vintage Audio CD Player.

Developed by Chris Gilland.
Pure Python: no wx, no ctypes, no NVDA imports.

toc is a list of track start offsets in CD frames (1/75 s), in track
order, plus a lead-out. Helper `toc_from_starts(starts_frames, leadout)`
builds the dict used here: {"tracks": [...frames...], "leadout": frame}
Seconds-based helpers convert MSF/seconds offsets to frames.
"""
import hashlib
import base64

FRAMES_PER_SECOND = 75


def _digitsum(n):
    total = 0
    while n > 0:
        total += n % 10
        n //= 10
    return total


def freedb_disc_id(toc):
    """Standard freedb/gnudb disc ID (8 hex chars) from a TOC.

    tracks: start offsets in frames; leadout: lead-out frame offset.
    Offsets in seconds are frame // 75; the classic algorithm uses the
    offset in seconds of each track, the sum of their decimal digits,
    and the total length in seconds (leadout - first track offset).
    """
    tracks = toc["tracks"]
    leadout = toc["leadout"]
    offsets_sec = [f // FRAMES_PER_SECOND for f in tracks]
    n = sum(_digitsum(o) for o in offsets_sec)
    t = (leadout // FRAMES_PER_SECOND) - offsets_sec[0]
    disc_id = ((n % 255) << 24) | (t << 8) | len(tracks)
    return "%08x" % disc_id


def freedb_query_args(toc):
    """Arguments for a CDDB query: disc id, track count, frame offsets,
    disc length in seconds (as the CDDB protocol expects)."""
    frames = list(toc["tracks"])
    disc_len = (toc["leadout"] + FRAMES_PER_SECOND * 2) // FRAMES_PER_SECOND
    # CDDB protocol uses frame offsets including a 150-frame (2 s) pregap
    # adjustment relative to absolute frames, which our TOC already is.
    return freedb_disc_id(toc), len(frames), frames, disc_len


def musicbrainz_disc_id(toc):
    """MusicBrainz DiscID from a TOC.

    The TOC string hashed is: first track number (2 hex), last track
    number (2 hex), then lead-out sector offset and each track's sector
    offset, each as 8-digit hex, for slots 0..99 (missing = 00000000).
    Sector offsets here are LBA = frames - 150 in the usual CD layout;
    our TOC frames are absolute (MSF 00:02:00 = frame 150 = LBA 0),
    so LBA = frame - 150.
    """
    tracks = toc["tracks"]
    first = 1
    last = len(tracks)

    def sector(frame):
        return max(0, frame - 150)

    parts = ["%02X" % first, "%02X" % last, "%08X" % sector(toc["leadout"])]
    for i in range(99):
        if i < len(tracks):
            parts.append("%08X" % sector(tracks[i]))
        else:
            parts.append("00000000")
    toc_str = "".join(parts)
    digest = hashlib.sha1(toc_str.encode("ascii")).digest()
    encoded = base64.b64encode(digest).decode("ascii")
    # MusicBrainz uses a URL/filename safe variant.
    return encoded.replace("+", ".").replace("/", "_").replace("=", "-")


def toc_string_for_musicbrainz(toc):
    """Human/debug TOC string: 1 <ntracks> <leadout LBA+150...> offsets."""
    offsets = [str(f) for f in toc["tracks"]]
    return "1 %d %d %s" % (len(offsets), toc["leadout"], " ".join(offsets))
