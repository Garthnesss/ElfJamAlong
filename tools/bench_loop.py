"""Loop prediction on the loop recorded from Live: is the first bass note of each bar the right root?

    uv run python tools/bench_loop.py [--rounds 6]

Plays tests/fixtures/virtual-guitar-am-dm-g-c-f-dm-e-am.wav (two passes of an 8-bar loop at
120 BPM, 2 s a bar) end to end, repeated to `--rounds` passes, through the detector, the engine
and a lead and a bass, once following only and once with the ProgressionTracker (`run --predict`).
Prints, per pass of the loop, how many bar-one bass notes were the true chord's root and how
many lead notes on the beat were chord tones, and when the tracker locked onto which loop length.
"""

from __future__ import annotations

import argparse
import sys
import wave
from pathlib import Path

import numpy as np

from elfjamalong.chords import ChordDetector
from elfjamalong.engine import Engine, Voice
from elfjamalong.loop import ProgressionTracker
from elfjamalong.melody import RuleBasedMelody
from elfjamalong.roles import BassLine
from elfjamalong.theory import Chord

FIXTURE = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "virtual-guitar-am-dm-g-c-f-dm-e-am.wav"
TRUTH = [Chord.parse(c) for c in "Am Dm G C F Dm E Am".split()]
BAR_S = 2.0


class _Recorder:
    def __init__(self, log: list, name: str, now: list):
        self.log, self.name, self.now = log, name, now

    def note_on(self, pitch: int, velocity: int) -> None:
        self.log.append((self.name, self.now[0], pitch))

    def note_off(self, pitch: int) -> None: ...


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rounds", type=int, default=6, help="passes of the 8-bar loop (the recording holds two)")
    args = ap.parse_args()
    with wave.open(str(FIXTURE)) as w:
        sr = w.getframerate()
        two_passes = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768
    two_passes = two_passes[: int(16 * BAR_S * sr)]
    audio = np.tile(two_passes, (args.rounds + 1) // 2)[: int(args.rounds * 8 * BAR_S * sr)]

    for predict in (False, True):
        now, log = [0.0], []
        det = ChordDetector(sr, clock=lambda: now[0], own_mode="off")
        tracker = ProgressionTracker(lambda: 120.0) if predict else None
        voices = [Voice("lead", RuleBasedMelody(seed=1), _Recorder(log, "lead", now)),
                  Voice("bass", BassLine(seed=1), _Recorder(log, "bass", now))]
        engine = Engine(voices, lambda: (det.chord, det.key) if det.active(4.0) else None, tracker=tracker)
        locks: list[tuple[float, int]] = []
        for i in range(0, len(audio), 480):
            det.feed(audio[i : i + 480])
            now[0] += 480 / sr
            engine.tick(now[0] * 2)
            if tracker is not None:
                bars = tracker.loop_steps // 16 if tracker.loop_steps else 0
                if not locks or locks[-1][1] != bars:
                    locks.append((round(now[0], 1), bars))
        rounds: dict[int, list[int]] = {}
        for voice, t, pitch in log:
            bar = int((t + 0.03) // BAR_S)
            if bar >= args.rounds * 8:
                continue
            want, step = TRUTH[bar % 8], round(t * 8)
            r = rounds.setdefault(bar // 8, [0, 0, 0, 0])
            if voice == "bass" and step % 16 == 0:
                r[0] += 1
                r[1] += pitch % 12 == want.root
            if voice == "lead" and step % 4 == 0:
                r[2] += 1
                r[3] += pitch % 12 in want.pitch_classes
        print("with --predict:" if predict else "following only:")
        for k, (bass, bass_root, lead, lead_tone) in sorted(rounds.items()):
            print(f"  pass {k + 1}: bass root on beat one {bass_root}/{bass}, lead chord tone on the beat {lead_tone}/{lead}")
        if predict:
            print("  loop length the tracker held, from which second: " + ", ".join(f"{t:g} s: {b} bars" for t, b in locks))
    return 0


if __name__ == "__main__":
    sys.exit(main())
