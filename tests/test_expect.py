"""Expect, then confirm: once a progression repeats, the detector is told the chord that is due,
and believes it on less evidence. A chord that is not there must still lose."""

import numpy as np

from elfjamalong.chords import ChordDetector
from elfjamalong.engine import Engine, Voice
from elfjamalong.loop import ProgressionTracker
from elfjamalong.melody import RuleBasedMelody
from elfjamalong.theory import Chord
from synth import strum

SR, BAR = 44100, 2.0  # 120 BPM, one chord a bar
A, B = ["Am", "F", "C", "G"], ["Em", "D", "Bm", "A"]


class _Sink:
    def note_on(self, pitch, velocity): ...
    def note_off(self, pitch): ...


def _reaction_times(seq, expect):
    """Seconds from each bar line until the detector names that bar's chord."""
    rng = np.random.default_rng(1)
    pcm = np.concatenate([strum(c, BAR, SR, strums=4, rng=rng) for c in seq])
    now = [0.0]
    det = ChordDetector(SR, clock=lambda: now[0], own_mode="off")
    engine = Engine([Voice("lead", RuleBasedMelody(seed=1), _Sink())],
                    lambda: (det.chord, det.key) if det.active(4.0) else None,
                    tracker=ProgressionTracker(lambda: 120.0), expect=det.expect if expect else None)
    seen = {}
    for i in range(0, len(pcm), 256):
        det.feed(pcm[i : i + 256])
        now[0] += 256 / SR
        engine.tick(now[0] * 2)
        bar = min(int(now[0] // BAR), len(seq) - 1)
        if bar not in seen and det.chord is not None and str(det.chord) == seq[bar]:
            seen[bar] = now[0] - bar * BAR
    return np.array([seen.get(b, 9.0) for b in range(len(seq))])


def test_a_repeating_progression_is_heard_sooner_and_leaving_it_costs_nothing():
    seq = A * 3 + B
    plain, expecting = _reaction_times(seq, False), _reaction_times(seq, True)
    assert expecting[4:12].mean() < plain[4:12].mean() - 0.03  # rounds 2 and 3: sooner
    assert (expecting[12:] <= plain[12:] + 0.02).all()  # a new progression: no slower
    assert (expecting < 1.0).all()


def test_only_triads_are_expected_and_none_clears_it():
    det = ChordDetector(SR)
    det.expect(Chord(9, "min"))
    assert det._expected == 21
    det.expect(Chord(7, "maj", seventh=True))
    assert det._expected == 7
    det.expect(None)
    assert det._expected is None


def test_the_engine_clears_the_expectation_when_nobody_is_playing():
    told = []
    engine = Engine([Voice("lead", RuleBasedMelody(seed=1), _Sink())], lambda: None,
                    tracker=ProgressionTracker(lambda: 120.0), expect=told.append)
    engine.tick(0.0)
    assert told == [None]
