"""End to end on real guitar: do the notes ElfJamAlong plays fit the chord that was really played?

    uv run python tools/bench_jam.py data/guitarset --model data/guitarset/model_holdout.npz
        [--mode detector|oracle|grid] [--predict] [--tile N] [--players 4,5]

`tools/bench_guitarset.py` scores the detector. This scores what the player hears: the whole
chain (audio -> ChordDetector -> Engine -> lead + bass) runs over GuitarSet comping excerpts on
a clock built from the annotated beats, and every note is judged against the lead-sheet chord
sounding when the note started. Use a model trained without the test players
(`tools/train_chords.py data/guitarset` writes data/guitarset/model_holdout.npz).

  --mode detector  the chord comes from the detector (as in `run`)
  --mode oracle    the chord is the lead sheet's: what the players would do with a perfect, instant listener
  --mode grid      detector, but its belief is only let go of just after a beat (an experiment; see --stay-*)
  --predict        add the ProgressionTracker, as `run --predict` does
  --tile N         play each excerpt N times end to end, so the progression repeats; results are per round
  --rotate         with --tile: each round is a different player's take of the same excerpt (same chart,
                   tempo and key; different hands, voicings and mistakes), starting from each player in
                   turn. Without it every round is the same recording, which flatters anything that
                   compares rounds. Needs as many --players as rounds, none of them heard by the model.

Each excerpt is cut to whole bars (first downbeat to last downbeat). With --tile there is a
splice where one round meets the next.
"""

from __future__ import annotations

import argparse
import io
import json
import sys
import wave
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from bench_guitarset import lead_sheet, reduce  # noqa: E402

from elfjamalong.chords import ChordDetector  # noqa: E402
from elfjamalong.engine import Engine, Voice  # noqa: E402
from elfjamalong.loop import ProgressionTracker  # noqa: E402
from elfjamalong.melody import RuleBasedMelody  # noqa: E402
from elfjamalong.roles import BassLine  # noqa: E402
from elfjamalong.theory import Key, scale_for  # noqa: E402

BLOCK = 441  # samples fed between engine ticks (10 ms at 44.1 kHz)


class _Recorder:
    def __init__(self, log: list, name: str, now: list):
        self.log, self.name, self.now = log, name, now

    def note_on(self, pitch: int, velocity: int) -> None:
        self.log.append((self.name, self.now[0], pitch))

    def note_off(self, pitch: int) -> None: ...


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", type=Path)
    ap.add_argument("--model", type=Path, help="chord model file (default: the shipped one, which has heard every player)")
    ap.add_argument("--mode", choices=["detector", "oracle", "grid"], default="detector")
    ap.add_argument("--predict", action="store_true")
    ap.add_argument("--expect", action="store_true", help="with --predict: the detector is told the expected chord")
    ap.add_argument("--set", nargs="*", default=[], help="detector settings, e.g. expect_boost=1.5")
    ap.add_argument("--tile", type=int, default=1)
    ap.add_argument("--rotate", action="store_true")
    ap.add_argument("--no-hedge", action="store_true", help="the bass plays beat one even when nothing is expected")
    ap.add_argument("--hedge-steps", type=int, default=4, help="longest the bass waits for a new chord, in sixteenths")
    ap.add_argument("--players", default="4,5")
    ap.add_argument("--stay-open", type=float, default=0.75, help="grid mode: `stay` just after a beat")
    ap.add_argument("--stay-shut", type=float, default=0.97, help="grid mode: `stay` the rest of the time")
    ap.add_argument("--window", type=float, default=0.28, help="grid mode: seconds after a beat that count as 'just after'")
    args = ap.parse_args()

    notes = zipfile.ZipFile(args.folder / "annotation.zip")
    audio_zip = zipfile.ZipFile(args.folder / "audio_mono-mic.zip")
    wavs = {Path(n).name: n for n in audio_zip.namelist() if n.endswith(".wav")}
    keep = {int(p) for p in args.players.split(",")}
    jams = sorted(n for n in notes.namelist() if n.endswith("_comp.jams") and int(Path(n).name[:2]) in keep)

    def load(name: str) -> dict:
        stem = Path(name).stem
        jam = json.loads(notes.read(name))
        beats = next(a for a in jam["annotations"] if a["namespace"] == "beat_position")["data"]
        key_label = next(a for a in jam["annotations"] if a["namespace"] == "key_mode")["data"][0]["value"]
        downs = [i for i, b in enumerate(beats) if b["value"]["position"] == 1]
        with wave.open(io.BytesIO(audio_zip.read(wavs[stem + "_mic.wav"]))) as w:
            sr = w.getframerate()
            pcm = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768
        return {"sheet": lead_sheet(jam), "key": Key.parse(key_label.replace(":", " ")), "sr": sr, "pcm": pcm,
                "beat_times": np.array([b["time"] for b in beats]), "first": downs[0], "bars": (downs[-1] - downs[0]) // 4,
                "style": stem.split("_")[1].split("-")[0].rstrip("0123456789")}

    # One sequence per excerpt: the same take N times, or (--rotate) one take per round from different players.
    by_chart: dict[str, dict[int, str]] = defaultdict(dict)
    for name in jams:
        by_chart[Path(name).name.split("_", 1)[1]][int(Path(name).name[:2])] = name
    sequences = []
    for chart, takes in sorted(by_chart.items()):
        order = sorted(takes)
        if args.rotate:
            if len(order) < args.tile:
                raise SystemExit(f"--rotate needs {args.tile} players for {args.tile} rounds; {chart} has {len(order)}")
            sequences += [[takes[order[(i + k) % len(order)]] for k in range(args.tile)] for i in range(len(order))]
        else:
            sequences += [[takes[p]] * args.tile for p in order]

    total = Counter()
    by_style: dict[str, Counter] = defaultdict(Counter)
    by_round: dict[int, dict[str, Counter]] = defaultdict(lambda: defaultdict(Counter))
    bar_counts = []
    cache: dict[str, dict] = {}
    for names in sequences:
        rounds = []
        for name in names:
            if name not in cache:
                cache[name] = load(name)
            rounds.append(cache[name])
        bars = min(r["bars"] for r in rounds)
        bar_counts.append(bars)
        round_beats = bars * 4
        sr, key, style = rounds[0]["sr"], rounds[0]["key"], rounds[0]["style"]
        starts = [r["beat_times"][r["first"]] for r in rounds]  # where each round begins in its own recording
        lengths = [r["beat_times"][r["first"] + round_beats] - s0 for r, s0 in zip(rounds, starts)]
        ends = np.cumsum(lengths)  # where each round ends in the joined audio
        pcm = np.concatenate([r["pcm"][int(s0 * sr) : int(s0 * sr) + int(n * sr)] for r, s0, n in zip(rounds, starts, lengths)])
        tempo = 60.0 * round_beats * len(rounds) / float(ends[-1])

        def place(t: float) -> tuple[int, float]:
            """Which round time `t` of the joined audio falls in, and the time in that round's own recording."""
            k = min(int(np.searchsorted(ends, t, side="right")), len(rounds) - 1)
            return k, starts[k] + t - (ends[k - 1] if k else 0.0)

        def beat_at(t: float) -> float:
            k, local = place(t)
            r = rounds[k]
            numbers = np.arange(len(r["beat_times"])) - r["first"]
            return 400.0 + k * round_beats + float(np.interp(local, r["beat_times"], numbers))

        def truth(t: float):
            k, local = place(t)
            seg = next((s for s in rounds[k]["sheet"] if s[0] <= local < s[1]), None)
            return (reduce(seg[2]), local - seg[0]) if seg else (None, 0.0)

        now = [0.0]
        settings = {"model_path": str(args.model)} if args.model else {}
        settings.update({k: float(v) for k, v in (kv.split("=", 1) for kv in args.set)})
        det = ChordDetector(sr, clock=lambda: now[0], own_mode="off", **settings)
        log: list = []

        def harmony():
            if args.mode == "oracle":
                want, _ = truth(now[0] + 0.03)
                return (want, key) if want is not None else None
            return (det.chord, det.key) if det.active(4.0) else None

        voices = [Voice("lead", RuleBasedMelody(seed=1), _Recorder(log, "lead", now)),
                  Voice("bass", BassLine(seed=1, hedge=not args.no_hedge, hedge_steps=args.hedge_steps), _Recorder(log, "bass", now))]
        engine = Engine(voices, harmony, tracker=ProgressionTracker(lambda: tempo) if args.predict else None,
                        expect=det.expect if args.expect else None)
        next_sample, heard = 0.05, []
        for i in range(0, len(pcm), BLOCK):
            if args.mode == "grid":
                since_beat = (beat_at(now[0]) % 1.0) * 60.0 / tempo
                det.stay = args.stay_open if since_beat < args.window else args.stay_shut
            det.feed(pcm[i : i + BLOCK])
            now[0] += BLOCK / sr
            engine.tick(beat_at(now[0]))
            while next_sample <= now[0]:
                heard.append((next_sample, det.chord))
                next_sample += 0.1

        # The detector, scored as tools/bench_guitarset.py scores it.
        for t, got in heard:
            want, into = truth(t)
            if want is None:
                continue
            for c in (total, by_style[style]):
                c["frames"] += 1
                c["right"] += got == want
                if into >= 0.5:
                    c["settled_frames"] += 1
                    c["settled"] += got == want
        total["flips"] += sum(a[1] != b[1] for a, b in zip(heard, heard[1:]))
        total["changes"] += sum(reduce(s[2]) is not None for r in rounds for s in r["sheet"][1:])

        # The bass at the start of each bar: its first note in the first half of the bar, and how late it came.
        first: dict[int, tuple[int, int, float]] = {}
        for voice, t, pitch in log:
            step = round(beat_at(t) * 4)
            if voice == "bass" and step % 16 < 8 and step // 16 not in first:
                first[step // 16] = (step, pitch, t)
        for bar_index, (step, pitch, t) in first.items():
            want, _ = truth(t + 0.03)
            if want is None or step >= (400 + len(rounds) * round_beats) * 4:
                continue
            for c in (total, by_style[style], by_round[place(t)[0]]["ALL"]):
                c["bass_entry"] += 1
                c["bass_entry_root"] += pitch % 12 == want.root
                c["bass_entry_wrong"] += pitch % 12 not in want.pitch_classes
                c["bass_entry_late"] += step % 16 > 0

        # What was played, against what was really sounding.
        for voice, t, pitch in log:
            want, _ = truth(t + 0.03)
            if want is None:
                continue
            step = round(beat_at(t) * 4)
            if step >= (400 + len(rounds) * round_beats) * 4:
                continue  # the bar line that ends the audio: nothing was played over it
            pc = pitch % 12
            in_round = by_round[place(t)[0]]
            for c in (total, by_style[style], in_round["ALL"], in_round[style]):
                if voice == "bass":
                    c["bass"] += 1
                    if step % 16 == 0:
                        c["bass_one"] += 1
                        c["bass_one_root"] += pc == want.root
                        c["bass_one_tone"] += pc in want.pitch_classes
                else:
                    c["lead"] += 1
                    c["lead_scale"] += pc in scale_for(want, key)
                    # A non-chord tone a semitone above a chord tone (F over C major) is the classic "avoid note".
                    c["lead_avoid"] += pc not in want.pitch_classes and (pc - 1) % 12 in want.pitch_classes
                    if step % 4 == 0:
                        c["lead_beat"] += 1
                        c["lead_beat_tone"] += pc in want.pitch_classes

    def pct(c: Counter, part: str, whole: str) -> str:
        return f"{100 * c[part] / max(1, c[whole]):5.1f}%"

    def line(label: str, c: Counter) -> str:
        return (f"{label:8s} chord right {pct(c, 'right', 'frames')} (settled {pct(c, 'settled', 'settled_frames')})"
                f" | bass on beat one: root {pct(c, 'bass_one_root', 'bass_one')}, any chord tone {pct(c, 'bass_one_tone', 'bass_one')}"
                f" | first bass note of the bar: root {pct(c, 'bass_entry_root', 'bass_entry')}, not a chord tone {pct(c, 'bass_entry_wrong', 'bass_entry')}, after beat one's first sixteenth {pct(c, 'bass_entry_late', 'bass_entry')}"
                f" | lead: in the true scale {pct(c, 'lead_scale', 'lead')}, chord tone on the beat {pct(c, 'lead_beat_tone', 'lead_beat')},"
                f" avoid notes {pct(c, 'lead_avoid', 'lead')}")

    extras = [f"mode {args.mode}"] + (["predict"] if args.predict else []) + (["expect"] if args.expect else []) + args.set + (["no hedge"] if args.no_hedge else [f"bass waits up to {args.hedge_steps}"])
    if args.tile > 1:
        extras.append(f"{args.tile} rounds, " + ("a different player each" if args.rotate else "the same take each"))
    if args.mode == "grid":
        extras.append(f"stay {args.stay_open}/{args.stay_shut}, window {args.window} s")
    print(f"{len(sequences)} runs ({min(bar_counts)}-{max(bar_counts)} bars a round), players {sorted(keep)}, "
          f"model {args.model or 'shipped'}, {', '.join(extras)}")
    print(line("ALL", total))
    print(f"         {total['lead']} lead and {total['bass']} bass notes; "
          f"{total['flips'] / max(1, total['changes']):.2f} reported chord changes per real change")
    for style in sorted(by_style):
        print(line(style, by_style[style]))
    if args.tile > 1:
        for r in sorted(by_round):
            c = by_round[r]["ALL"]
            styles = ", ".join(f"{k} {pct(v, 'bass_one_root', 'bass_one').strip()}" for k, v in sorted(by_round[r].items()) if k != "ALL")
            print(f"round {r + 1}: bass on beat one: root {pct(c, 'bass_one_root', 'bass_one')} ({styles}), "
                  f"any chord tone {pct(c, 'bass_one_tone', 'bass_one')} | first bass note of the bar: root {pct(c, 'bass_entry_root', 'bass_entry')}, "
                  f"not a chord tone {pct(c, 'bass_entry_wrong', 'bass_entry')}, late {pct(c, 'bass_entry_late', 'bass_entry')} | lead chord tone on the beat {pct(c, 'lead_beat_tone', 'lead_beat')}, "
                  f"in the true scale {pct(c, 'lead_scale', 'lead')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
