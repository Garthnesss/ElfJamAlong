"""Following a guitar that is not tuned to A440 (`ChordDetector(tuning="auto")`, `run --tuning`)."""
import importlib.util
from pathlib import Path

import numpy as np
import pytest

from elfjamalong.chords import ChordDetector
from elfjamalong.cli import _tuning, tuning_note
from elfjamalong.features import ChromaBands

from synth import strum

SR = 44100
PROGRESSION = ["C", "G", "Am", "F", "Em", "D", "Bm", "E"]


def shifted(audio: np.ndarray, cents: float) -> np.ndarray:
    at = np.arange(0, len(audio) - 1, 2 ** (cents / 1200))
    return np.interp(at, np.arange(len(audio)), audio).astype(np.float32)


def play(cents: float, own: list[int] = (), **settings):
    """The progression, 2 s a chord, `cents` sharp. Returns the detector and the chord heard
    over the second half of each bar (a list of chord names per bar)."""
    now = [0.0]
    det = ChordDetector(SR, clock=lambda: now[0], **settings)
    for pitch in own:
        det.own_note_on(pitch)
    rng = np.random.default_rng(3)
    bars = []
    for name in PROGRESSION:
        audio = shifted(strum(name, 2.0, SR, rng=rng), cents)
        if own:  # our own notes, at A440, mixed in quietly
            t = np.arange(len(audio)) / SR
            for pitch in own:
                f0 = 440 * 2 ** ((pitch - 69) / 12)
                audio = audio + 0.03 * np.sin(2 * np.pi * f0 * t).astype(np.float32)
        heard = []
        for i in range(0, len(audio), 512):
            det.feed(audio[i : i + 512])
            now[0] += 512 / SR
            if i > len(audio) // 2:
                heard.append(str(det.chord))
        bars.append(heard)
    return det, bars


def right_share(bars) -> float:
    return np.mean([np.mean([h == want for h in heard]) for want, heard in zip(PROGRESSION, bars)])


@pytest.mark.parametrize("cents", [-35, -20, 25, 40])
def test_estimates_how_far_the_guitar_is_from_a440(cents):
    det, _ = play(cents, tuning="auto")
    assert det.tuning == pytest.approx(cents, abs=4)


def test_an_in_tune_guitar_is_left_alone():
    det, _ = play(0, tuning="auto")
    assert abs(det.tuning) < 4
    assert det._bands.tuning_cents == 0.0  # inside the dead zone: the classifier's own pitch map


def test_a_sharp_guitar_is_followed_only_with_tuning_on():
    _, off = play(42)
    _, auto = play(42, tuning="auto")
    assert right_share(auto) > 0.9
    assert right_share(off) < right_share(auto) - 0.3  # the problem it fixes: 42 cents sharp reads as the next semitone


def test_our_own_notes_at_a440_do_not_pull_the_estimate():
    det, _ = play(-30, own=[69, 76, 81], tuning="auto")
    assert det.tuning == pytest.approx(-30, abs=5)


def test_a_fixed_tuning_moves_the_pitch_map_at_once():
    det = ChordDetector(SR, tuning=-30.0)
    assert det.tuning == -30.0 and det._bands.tuning_cents == -30.0


def test_pitch_map_moves_but_own_note_mask_stays_at_a440():
    bands = ChromaBands(SR)
    a440 = bands.harmonic_mask([69])
    plain = bands.matrix.copy()
    bands.retune(30)
    assert not np.allclose(bands.matrix, plain)
    assert np.array_equal(bands.harmonic_mask([69]), a440)
    bands.retune(0)
    assert np.allclose(bands.matrix, plain)


def test_cli_tuning_option_and_status_note():
    assert _tuning("auto") == "auto" and _tuning("off") == "off" and _tuning("-12.5") == -12.5
    for bad in ("sharp", "60"):
        with pytest.raises(Exception):
            _tuning(bad)
    assert tuning_note(None) == "" and tuning_note(6) == ""
    assert "28 cents sharp" in tuning_note(28.4) and "31 cents flat" in tuning_note(-31)


def test_bench_detune_shifts_pitch():
    path = Path(__file__).resolve().parents[1] / "tools" / "bench_guitarset.py"
    spec = importlib.util.spec_from_file_location("bench_guitarset", path)
    bench = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bench)
    t = np.arange(SR) / SR
    out, rate = bench.detune(np.sin(2 * np.pi * 440 * t).astype(np.float32), 100)
    peak = np.argmax(np.abs(np.fft.rfft(out[:SR // 2] * np.hanning(SR // 2)))) * 2
    assert rate == pytest.approx(2 ** (1 / 12)) and peak == pytest.approx(466.2, abs=2)
