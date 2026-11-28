"""Unit tests for play-order logic. Run: python3 tests/test_playorder.py
Developed by Chris Gilland."""
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "addon",
                                "globalPlugins", "vintageAudioCDPlayer"))
from playorder import PlayOrder, REPEAT_OFF, REPEAT_ONE, REPEAT_ALL, \
    MODE_OFF, MODE_SHUFFLE, MODE_INTRO


def test_repeat_cycling():
    o = PlayOrder(5)
    assert o.repeat == REPEAT_OFF
    assert o.cycle_repeat() == REPEAT_ONE
    assert o.cycle_repeat() == REPEAT_ALL
    assert o.cycle_repeat() == REPEAT_OFF


def test_mode_cycling():
    o = PlayOrder(5, rng=random.Random(1))
    assert o.mode == MODE_OFF
    assert o.cycle_mode() == MODE_SHUFFLE
    assert o.cycle_mode() == MODE_INTRO
    assert o.cycle_mode() == MODE_OFF


def test_normal_end_stops():
    o = PlayOrder(2)
    o.start(1)
    assert o.natural_end() == 2
    assert o.natural_end() is None


def test_repeat_one_natural():
    o = PlayOrder(3)
    o.start(2)
    o.cycle_repeat()
    assert o.repeat == REPEAT_ONE
    assert o.natural_end() == 2
    assert o.natural_end() == 2


def test_repeat_all_natural_wraps():
    o = PlayOrder(2)
    o.start(1)
    o.cycle_repeat(); o.cycle_repeat()
    assert o.repeat == REPEAT_ALL
    assert o.natural_end() == 2
    assert o.natural_end() == 1


def test_repeat_does_not_hook_manual():
    o = PlayOrder(3)
    o.start(1)
    o.cycle_repeat()  # repeat one
    assert o.manual_next() == 2  # manual next still advances


def test_shuffle_is_permutation():
    o = PlayOrder(10, rng=random.Random(7))
    o.cycle_mode()  # shuffle
    assert sorted(o.sequence) == list(range(1, 11))


def test_shuffle_completion_resets_mode():
    o = PlayOrder(3, rng=random.Random(3))
    o.cycle_mode()
    assert o.mode == MODE_SHUFFLE
    o.start(o.sequence[0])
    seen = [o.natural_end(), o.natural_end(), o.natural_end()]
    assert seen[-1] is None
    assert o.mode == MODE_OFF


def test_shuffle_manual_next_stays_shuffle():
    o = PlayOrder(5, rng=random.Random(2))
    o.cycle_mode()
    o.start(o.sequence[0])
    nxt = o.manual_next()
    assert nxt is not None and o.mode == MODE_SHUFFLE
    prv = o.manual_previous()
    assert prv is not None and o.mode == MODE_SHUFFLE


def test_intro_manual_next_forces_off():
    o = PlayOrder(4)
    o.cycle_mode(); o.cycle_mode()
    assert o.mode == MODE_INTRO
    o.start(1)
    nxt = o.manual_next()
    assert nxt == 2
    assert o.mode == MODE_OFF


def test_intro_manual_previous_forces_off():
    o = PlayOrder(4)
    o.cycle_mode(); o.cycle_mode()
    o.start(3)
    prv = o.manual_previous()
    assert prv == 2
    assert o.mode == MODE_OFF


def test_intro_completion_resets_mode():
    o = PlayOrder(2)
    o.cycle_mode(); o.cycle_mode()
    o.start(1)
    assert o.intro_limit() == 15.0
    assert o.natural_end() == 2
    assert o.mode == MODE_INTRO
    assert o.natural_end() is None
    assert o.mode == MODE_OFF


def test_intro_switch_midtrack_no_restart():
    o = PlayOrder(3)
    o.start(2)
    o.cycle_mode()  # shuffle keeps current at head
    assert o.sequence[o.index] == 2


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("PASS", t.__name__)
    print("All %d play-order tests passed." % len(tests))
