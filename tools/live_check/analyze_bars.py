"""Score a run from measure.py bar by bar: is the first bass note of each bar the loop chord's root?

usage: uv run python -I tools/live_check/analyze_bars.py RUN.json [--bass-channel 1] [--lead-channel 0]

Needs a run made with --split-channels (lead on wire channel 0, bass on 1). Bar positions come
from Live's song time, polled twice a second by measure.py and interpolated; the clip starts on
the bar after it was fired. Prints, per pass of the 8-bar loop, how many bar-one bass notes were
the root, how many were the previous bar's root (played late), and how many lead notes on a beat
were chord tones.
"""
import argparse, bisect, json

TRUTH = "Am Dm G C F Dm E Am".split()
ROOT = {"Am": 9, "Dm": 2, "G": 7, "C": 0, "F": 5, "E": 4}
TONES = {"Am": {9, 0, 4}, "Dm": {2, 5, 9}, "G": {7, 11, 2}, "C": {0, 4, 7}, "F": {5, 9, 0}, "E": {4, 8, 11}}

ap = argparse.ArgumentParser()
ap.add_argument("run")
ap.add_argument("--bass-channel", type=int, default=1)
ap.add_argument("--lead-channel", type=int, default=0)
a = ap.parse_args()
d = json.load(open(a.run))
samples = [s for s in d["samples"] if s[1] is not None]
wall, song = [s[0] for s in samples], [s[1] for s in samples]


def song_at(t):
    i = bisect.bisect_left(wall, t)
    if i == 0 or i >= len(wall):
        return None
    return song[i - 1] + (song[i] - song[i - 1]) * (t - wall[i - 1]) / (wall[i] - wall[i - 1])


if samples[0][2]:  # transport already running: the clip launches on the next bar
    start = (int(d["fire_song"] // 4) + 1) * 4
else:  # firing the clip started the transport, from wherever Live put the song position
    s0 = next(s[1] for s in samples if s[2])
    start = int(s0 // 4) * 4
notes = []  # (beat since the clip started, channel, pitch)
for t, kind, pitch, vel, ch in d["midi"]:
    s = song_at(t)
    if kind == "note_on" and vel and s is not None and s >= start - 0.5 and t <= d["t_stop"]:
        notes.append((s - start, ch, pitch))


def score(phase):
    passes = {}
    for beat, ch, pitch in notes:
        sixteenth = round(beat * 4)
        if abs(beat * 4 - sixteenth) > 0.6:
            continue
        bar = sixteenth // 16
        chord = TRUTH[(bar + phase) % 8]
        p = passes.setdefault(bar // 8, [0, 0, 0, 0])
        if ch == a.bass_channel and sixteenth % 16 == 0:
            p[0] += 1
            p[1] += pitch % 12 == ROOT[chord]
            p.append(pitch % 12 == ROOT[TRUTH[(bar + phase - 1) % 8]] and pitch % 12 != ROOT[chord])
        if ch == a.lead_channel and sixteenth % 4 == 0:
            p[2] += 1
            p[3] += pitch % 12 in TONES[chord]
    return passes


phase = 0  # the clip starts on its first bar
passes = score(phase)
print(f"{a.run}: args {d['args']!r}; clip start at song beat {start}")
for k, (b, br, l, lt, *late) in sorted(passes.items()):
    print(f"  pass {k + 1}: bass root on beat one {br}/{b} (previous bar's root {sum(late)}), lead chord tone on the beat {lt}/{l}")
b = sum(p[0] for k, p in passes.items() if k >= 2)
br = sum(p[1] for k, p in passes.items() if k >= 2)
print(f"  from pass 3 on: bass root on beat one {br}/{b}")
