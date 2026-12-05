"""Audio features for chord recognition: pitch-class energy in three registers.

The low register mostly carries the root, the upper ones the rest of the chord, so
keeping them apart lets a classifier tell a chord from its fifth-related neighbours.
"""

from __future__ import annotations

import numpy as np

BANDS = ((75.0, 220.0), (220.0, 660.0), (660.0, 2000.0))
N_FEATURES = 12 * len(BANDS)
SMOOTH_S = 0.07  # time constant of the feature smoothing; the classifier is trained with the same value


# Samples of audio (at 48 kHz; scaled for other rates) analysed for each register. The bass needs a
# long window to tell neighbouring semitones apart; the upper registers can use a shorter, more
# recent one, so a new chord's upper notes count sooner. The classifier is trained with the same values.
BAND_FFT = (8192, 8192, 8192)


class ChromaBands:
    def __init__(self, sample_rate: float, n_fft: int = 8192, band_fft: tuple[int, ...] | None = None):
        self.n_fft = n_fft
        scale = n_fft / 8192  # band_fft is given for an 8192-sample frame
        sizes = [min(n_fft, max(256, int(round(b * scale)))) for b in (band_fft or BAND_FFT)]
        self._parts = []  # (fft size, window, mask of rfft bins kept)
        freqs, bin_hz, rows = [], [], []
        offset = 0
        for size in sorted(set(sizes), reverse=True):
            f = np.fft.rfftfreq(size, 1 / sample_rate)
            regs = [i for i, s in enumerate(sizes) if s == size]
            keep = np.zeros(len(f), dtype=bool)
            for i in regs:
                lo, hi = BANDS[i]
                keep |= (f >= lo) & (f <= hi)
            self._parts.append((size, np.hanning(size).astype(np.float32), keep))
            part = f[keep]
            midi = 69 + 12 * np.log2(part / 440.0)
            dist = ((midi[None, :] - np.arange(12)[:, None] + 6) % 12) - 6
            to_chroma = np.exp(-0.5 * (dist / 0.35) ** 2)
            for i in regs:
                lo, hi = BANDS[i]
                inside = (part >= lo) & (part < hi + (hi == BANDS[-1][1]))
                rows.append((i, offset, to_chroma * inside))
            freqs.append(part)
            bin_hz.append(np.full(len(part), sample_rate / size))
            offset += len(part)
        self.freqs = np.concatenate(freqs)
        self.f_max = float(self.freqs.max())
        self.bin_hz = np.concatenate(bin_hz)  # per bin: the parts have different resolutions
        self.matrix = np.zeros((N_FEATURES, offset))
        for i, start, block in rows:
            self.matrix[12 * i : 12 * i + 12, start : start + block.shape[1]] = block
        self.row_total = self.matrix.sum(axis=1)

    def spectrum(self, frame: np.ndarray) -> np.ndarray:
        """Log-compressed magnitude spectrum of one n_fft-long frame, band-limited.

        With shorter windows for some registers, their bins come from the newest samples of the frame.
        """
        out = []
        for size, window, keep in self._parts:
            mag = np.abs(np.fft.rfft(frame[-size:] * window))[keep]
            out.append(np.log1p(50 * mag / (size / 4)))
        return out[0] if len(out) == 1 else np.concatenate(out)

    def features(self, log_spectrum: np.ndarray, keep: np.ndarray | None = None) -> np.ndarray:
        """36 values: 12 pitch classes x 3 registers (not normalised).

        `keep` (1 = usable bin, 0 = hidden) marks bins covered by notes we are
        playing ourselves. A hidden bin is unknown, not silent, so each feature is
        scaled back up from the bins that are left.
        """
        if keep is None:
            return self.matrix @ log_spectrum
        available = (self.matrix @ keep) / self.row_total
        return (self.matrix @ (log_spectrum * keep)) / np.maximum(available, 0.25)

    def harmonic_mask(self, pitches) -> np.ndarray | None:
        """Bins free of the harmonics of these MIDI pitches (None if there are none)."""
        keep = None
        for pitch in pitches:
            if keep is None:
                keep = np.ones(len(self.freqs))
            f0 = 440.0 * 2 ** ((pitch - 69) / 12)
            for h in range(1, 13):
                f = f0 * h
                if f > self.f_max + 50:
                    break
                half = np.maximum(2.5 * self.bin_hz, f * (2 ** (0.4 / 12) - 1))
                keep[np.abs(self.freqs - f) <= half] = 0.0
        return keep


def rotate(features: np.ndarray, semitones: int) -> np.ndarray:
    """Transpose features by rolling every register's 12 pitch classes (last axis = 36)."""
    shape = features.shape
    return np.roll(features.reshape(*shape[:-1], len(BANDS), 12), semitones, axis=-1).reshape(shape)
