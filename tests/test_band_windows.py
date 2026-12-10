"""Shorter analysis windows for the upper registers, chosen by the model file."""

import numpy as np

from elfjamalong.chords import ChordDetector, ChordModel, MODEL_PATH
from elfjamalong.features import BAND_FFT, ChromaBands

SR = 48000


def _tone_mix(midis, n):
    t = np.arange(n) / SR
    return sum(np.sin(2 * np.pi * 440 * 2 ** ((m - 69) / 12) * t) for m in midis).astype(np.float32)


def test_one_window_for_all_registers_is_the_default():
    assert BAND_FFT == (8192, 8192, 8192)
    bands = ChromaBands(SR)
    assert [size for size, _, _ in bands._parts] == [8192]
    assert bands.matrix.shape == (36, len(bands.freqs))


def test_upper_registers_hear_the_newest_samples_with_a_short_window():
    # An old note fills the frame except the last 2048 samples, where a new one starts (middle register).
    frame = _tone_mix([69], 8192)  # A4
    frame[-2048:] = _tone_mix([73], 2048)  # C#5
    share = {}
    for name, band_fft in (("long", (8192, 8192, 8192)), ("short", (8192, 4096, 2048))):
        bands = ChromaBands(SR, band_fft=band_fft)
        f = bands.features(bands.spectrum(frame)).reshape(3, 12)
        share[name] = f[1, 1] / (f[1, 9] + f[1, 1])  # C# against A
    assert share["short"] > share["long"] + 0.1


def test_the_detector_uses_the_windows_its_model_was_trained_with(tmp_path):
    with np.load(MODEL_PATH) as d:
        model = dict(d)
    model["band_fft"] = np.array([8192, 4096, 2048])
    path = tmp_path / "model.npz"
    np.savez(path, **model)
    det = ChordDetector(SR, model_path=path)
    assert sorted(size for size, _, _ in det._bands._parts) == [2048, 4096, 8192]
    model.pop("band_fft")
    np.savez(path, **model)
    assert ChordModel(path).band_fft == (8192, 8192, 8192)  # older model files keep one window


def test_hiding_own_notes_works_across_window_sizes():
    bands = ChromaBands(SR, band_fft=(8192, 4096, 2048))
    keep = bands.harmonic_mask([69])
    assert keep is not None and keep.shape == bands.freqs.shape
    hidden = bands.freqs[keep == 0]
    assert np.any(np.abs(hidden - 440) < 30) and np.any(np.abs(hidden - 880) < 50)


def test_own_notes_are_hidden_widely_for_the_chord_and_narrowly_for_activity():
    """For the chord, a short window's wider lobe must be covered or our own lead note leaks in
    (Em with our C read as C). For "is the player playing?", masking 2.5 coarse bins per harmonic
    of a whole trio hid most of the upper registers and the own-notes fixture missed a change."""
    def hidden_hz(bands, **kw):
        near = np.abs(bands.freqs - 880) < 100  # second harmonic of A4, upper registers
        return np.ptp(bands.freqs[near & (bands.harmonic_mask([69], **kw) == 0)])

    one, three = ChromaBands(SR), ChromaBands(SR, band_fft=(8192, 4096, 2048))
    assert hidden_hz(three) > hidden_hz(one) + SR / 2048
    assert hidden_hz(three, narrow=True) <= hidden_hz(one) + 2 * SR / 2048
    assert np.array_equal(one.harmonic_mask([69]), one.harmonic_mask([69], narrow=True))
