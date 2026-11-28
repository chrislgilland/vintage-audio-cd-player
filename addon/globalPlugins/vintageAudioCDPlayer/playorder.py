"""Play-order logic for Vintage Audio CD Player.

Developed by Chris Gilland.
Pure Python: no wx, no ctypes, no NVDA imports. Unit-testable anywhere.
"""
import random

REPEAT_OFF = "off"
REPEAT_ONE = "one"
REPEAT_ALL = "all"
_REPEAT_CYCLE = [REPEAT_OFF, REPEAT_ONE, REPEAT_ALL]
REPEAT_LABELS = {REPEAT_OFF: "Repeat off", REPEAT_ONE: "Repeat one",
                 REPEAT_ALL: "Repeat all"}

MODE_OFF = "off"
MODE_SHUFFLE = "shuffle"
MODE_INTRO = "intro"
_MODE_CYCLE = [MODE_OFF, MODE_SHUFFLE, MODE_INTRO]
MODE_LABELS = {MODE_OFF: "Play mode off", MODE_SHUFFLE: "Play mode shuffle",
               MODE_INTRO: "Play mode intro scan"}

INTRO_SECONDS = 15.0


class PlayOrder:
    """Tracks repeat state, play mode, and the current play sequence.

    The sequence is a list of track numbers (1-based) in the order they
    will be played naturally. In normal/intro mode it is 1..N; in
    shuffle mode it is a random permutation.
    """

    def __init__(self, track_count, rng=None):
        self.track_count = max(0, int(track_count))
        self.repeat = REPEAT_OFF
        self.mode = MODE_OFF
        self._rng = rng if rng is not None else random.Random()
        self.sequence = list(range(1, self.track_count + 1))
        self.index = 0  # position within sequence

    # -- cycling -----------------------------------------------------
    def cycle_repeat(self):
        i = _REPEAT_CYCLE.index(self.repeat)
        self.repeat = _REPEAT_CYCLE[(i + 1) % len(_REPEAT_CYCLE)]
        return self.repeat

    def cycle_mode(self):
        i = _MODE_CYCLE.index(self.mode)
        self.mode = _MODE_CYCLE[(i + 1) % len(_MODE_CYCLE)]
        if self.mode == MODE_SHUFFLE:
            self._build_shuffle(keep_current=True)
        elif self.mode == MODE_OFF:
            self._build_normal(keep_current=True)
        elif self.mode == MODE_INTRO:
            self._build_normal(keep_current=True)
        return self.mode

    def reset_modes(self):
        """Stop was pressed: Repeat and Play Mode both disengage."""
        self.repeat = REPEAT_OFF
        if self.mode != MODE_OFF:
            self.mode = MODE_OFF
            self._build_normal(keep_current=True)

    # -- sequence building -------------------------------------------
    def _current_track(self):
        if not self.sequence:
            return None
        return self.sequence[self.index]

    def _build_normal(self, keep_current=False):
        cur = self._current_track() if keep_current else None
        self.sequence = list(range(1, self.track_count + 1))
        self.index = self.sequence.index(cur) if cur in self.sequence else 0

    def _build_shuffle(self, keep_current=False):
        cur = self._current_track() if keep_current else None
        tracks = list(range(1, self.track_count + 1))
        self._rng.shuffle(tracks)
        if cur in tracks:
            # Start the shuffled pass at the current track so switching
            # mode mid-track does not restart or jump.
            tracks.remove(cur)
            tracks.insert(0, cur)
        self.sequence = tracks
        self.index = 0

    def start(self, track=1):
        """Begin a fresh pass starting at the given track."""
        if self.mode == MODE_SHUFFLE:
            tracks = list(range(1, self.track_count + 1))
            self._rng.shuffle(tracks)
            if track in tracks:
                tracks.remove(track)
                tracks.insert(0, track)
            self.sequence = tracks
            self.index = 0
        else:
            self.sequence = list(range(1, self.track_count + 1))
            self.index = self.sequence.index(track) if track in self.sequence else 0
        return self._current_track()

    def set_current(self, track):
        """Move the sequence pointer to a track (e.g. chosen from list)."""
        if track in self.sequence:
            self.index = self.sequence.index(track)
        return self._current_track()

    # -- manual navigation ---------------------------------------------
    def manual_next(self):
        """User pressed Next. Returns next track or None at the end.

        In Intro Scan this forces Play Mode to Off (the landed track
        plays in full). In Shuffle, Shuffle stays on.
        """
        was_intro = (self.mode == MODE_INTRO)
        if self.index + 1 < len(self.sequence):
            self.index += 1
            nxt = self._current_track()
        else:
            nxt = None
        if was_intro:
            self.mode = MODE_OFF
            if nxt is not None:
                self._build_normal()
                self.index = self.sequence.index(nxt)
        return nxt

    def manual_previous(self):
        was_intro = (self.mode == MODE_INTRO)
        if self.index > 0:
            self.index -= 1
            prv = self._current_track()
        else:
            prv = self._current_track()
        if was_intro:
            self.mode = MODE_OFF
            if prv is not None:
                self._build_normal()
                self.index = self.sequence.index(prv)
        return prv

    # -- natural completion ---------------------------------------------
    def natural_end(self):
        """Current track finished on its own (or its intro scan elapsed).

        Returns the next track to play, or None meaning stop completely.
        Side effect: finishing a Shuffle or Intro Scan pass resets
        Play Mode to Off when playback stops.
        """
        if self.mode == MODE_INTRO:
            # Intro scan advances like a normal track end until the
            # last track, then stops and resets the mode.
            if self.index + 1 < len(self.sequence):
                self.index += 1
                return self._current_track()
            self.mode = MODE_OFF
            return None
        if self.repeat == REPEAT_ONE:
            return self._current_track()
        if self.index + 1 < len(self.sequence):
            self.index += 1
            return self._current_track()
        # End of the sequence.
        if self.mode == MODE_SHUFFLE:
            self.mode = MODE_OFF
            if self.repeat == REPEAT_ALL:
                self._build_shuffle()
                return self._current_track()
            return None
        if self.repeat == REPEAT_ALL and self.sequence:
            self.index = 0
            return self._current_track()
        return None

    def intro_limit(self):
        """Seconds to play of the current track, or None for full track."""
        if self.mode == MODE_INTRO:
            return INTRO_SECONDS
        return None
