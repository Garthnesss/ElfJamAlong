# ElfJamAlong — Status

_Last updated: 2026-11-16_ (audit: [docs/AUDIT_2026-11-16.md](docs/AUDIT_2026-11-16.md); everything else as of 2026-11-13)

## Where it stands
A working terminal prototype. It follows chords played in Ableton Live and plays a lead and bass back through a virtual MIDI port. It has been heard working with a virtual guitar; it has **not** been played with a real guitar in the room.

## Verified
Heard or measured, not just built.

| What | How it was verified |
|---|---|
| MIDI reaches Live and plays an instrument | Garth heard the demo and the lead on the electric piano track (2026-11-09) |
| Note timing | Note-ons within 3 ms of the sixteenth-note grid, measured on the virtual port |
| Driverless tap of Live's output | Captured Live at a healthy level; chords read correctly from it |
| Follows a virtual guitar in Live | 8-bar strummed loop (Am Dm G C F Dm E Am), lead + bass on: one misread in three passes |
| Capture | 8 bars → MIDI file and a new clip on the Live track |
| Chord accuracy on real guitar | GuitarSet, players the model did not train on, scored live-style every 0.1 s (below) |
| Reaction on the recorded Live loop | Mean 0.27 s, worst 0.33 s, no wrong chords (before 2026-11-12: 0.29 s, worst 0.51 s) |
| Link Audio reception | `linktap` received its own test sender's 440 Hz channel on one machine (Linux): found by name, right sample rate, two seconds with no gaps. Not yet against Live |
| Learned lead predicts unseen players | Loss per sixteenth 1.08 on players 04–05 against 1.41 for bar position alone (trained on 00–03). Says nothing about how it sounds |
| Unit tests | 68 passed, 1 skipped (the real own-notes fixture, not recorded yet), 1 expected failure (stopping through the tap), on the uncommitted working tree, 2026-11-16 |
| **What is played, against the chord really played** (2026-11-16, `tools/bench_jam.py`, GuitarSet players 04–05, 60 excerpts, model trained on 00–03, microphone audio, rule-based lead and bass) | With the detector's chords: the bass on beat one is the true root **16.0%** of the time and any tone of the true chord 48.2%; lead notes on the beat are chord tones 61.5%; lead notes are inside the true scale 94.1%. With the true chords: 100%, 100%, 91.8%, 100%. The detector in the same run: 69.7% right, 78.8% settled. (Figures from the corrected tool; the first version read 17.1%) |
| **Loop prediction on the loop recorded from Live** (2026-11-16, `tools/bench_loop.py`, six passes of the 8-bar loop) | Following: bar-one bass root 1 of 8 on every pass. `--predict` in the working tree: **8 of 8 from the third pass**, locked onto 8 bars at 32.3 s. `--predict` as committed: never locks. Not heard in Live |
| **Form memory on real guitar** (2026-11-16, same bench and players, `loop.py` rewritten) | Bass root on beat one with `--predict`, rounds 1 / 2 / 3: **26.5% / 45.6% / 53.2%** (following: 14.6 / 16.7 / 16.6). Round 3 by style: rock 78.6%, singer-songwriter 81.6%, bossa nova 51.7%, jazz 33.3%, funk 20.5%. Any chord tone on beat one, round 3: 69.6% (following 47.6%). Lead in the true scale, round 3: 95.5% (following 94.9%). A single pass, players 04–05: root 16.0% → 28.9%, any chord tone 48.2% → 55.4%, lead in scale 94.1% → 94.2% |
| **Bass waits when nothing is expected** (2026-11-17, `bench_jam.py`, `--predict`, `--bass-hedge on` against `off`) | First bass note of the bar, single pass, players 04–05: the root **72.6%** against 33.2%, not a chord tone **18.1%** against 41.7%, but later than beat one's first sixteenth in **84.1%** of bars against 7.0%. Different player each round, round 3: root 70.1% against 53.2%, not a chord tone 18.8% against 30.4%, late in 41.1% of bars. Waiting an eighth instead of a beat: root 55.0%, wrong 30.4% (single pass), no fewer late bars. Following without `--predict`: root 21.2%, wrong 48.4%. Not listened to |
| **Form memory in Live** (2026-11-16, Live 12.4, 117 BPM, the Virtual strummer clip Am Dm G C F Dm E Am over Link Audio, `run --source link --link-channel strummer --preset duo --split-channels`, 100 s each, scored with `tools/live_check/analyze_bars.py`; logs in `docs/live-runs-2026-11-16/`) | Bar-one bass root per pass, following: 0/7, then 1/8 every pass (the previous bar's root 7 times in 8). **With `--predict`: 0/7, 7/8, then 8/8 on every pass (33/33 from pass 3).** Lead chord tones on the beat from pass 3: 48/52 against 32/50 following. Same figures as the offline bench. Voices stopped 5.9 s after the clip was stopped. Measured from the MIDI port and Live's song time; **not listened to** |
| **Form memory on the loop recorded from Live** (2026-11-16, `tools/bench_loop.py`) | Bar-one bass root per pass: 0/7, **7/8**, then 8/8 (old tracker: 0/7, 1/8, then 8/8). Expecting from 20 s instead of 32 s. Not heard in Live |
| **Loop prediction on real guitar, old tracker** (2026-11-16, `bench_jam.py --tile 3 --rotate --predict`, players 03–05, model trained on 00–02; each chart played three times, **a different player each round**; the progressions are 11–15 bars) | Third round, bass root on beat one: 16.6% following; 16.8% with loops up to 8 bars; **27.2% with loops up to 16 bars** (rock 45.3%, singer-songwriter 43.6%, bossa nova 19.7%, funk 14.1%, jazz 13.2%). With the same recording repeated three times it reads 57.2%, which flatters it |
| Follows the guitar loop with the trio audible through the tap (2026-11-13, Mac, Live 12, virtual guitar Am Dm G C F Dm E Am at 117 BPM, 40 s, `tools/live_check/measure.py`) | Right 89.9% of the time over the run, **92.4% once 0.6 s past each change**; wrong chords were 0.05–0.1 s blips (Dm for Am, G for Dm) after a 1.6 s warm-up. Raw data in `docs/handoff-2026-11-13/runs/` |
| Link Audio from Live: **Live sends every track on its own channel** | `elfjamalong devices` lists `Live/Guitar stand-in`, `Live/ElfJamAlong`, `Live/Main`, one per track and return. `run --source link --link-channel Guitar`: 90.9% right overall, **92.5% settled**, and the chord went to "-" 6.9 s after the clip stopped. Link Audio was already On in Live's Settings (name "Live", latency 100 ms) |
| `tools/linktap/build.sh` on macOS | Builds unchanged with Apple clang 21 (pass `LINK_SDK=<a clone of the Link SDK>` to skip the git clone). `uv run pytest -q` with `linktap --send-tone` running: 63 passed, 1 skipped, so the `link_audio` test passes. Built by a Muse subagent and re-run by the lead |
| Note starts sit on Live's sixteenth-note grid | Note-on times against Live's song clock: median 11–14 ms after the grid, standard deviation 5 ms, worst 33 ms, over 400–850 notes per run. The song clock was polled twice a second, so this is good to about ±30 ms. Not checked by recording the track inside Live |
| `calibrate` against Live | Three runs, median delay 53, 57 and 55 ms (7–8 of 8 notes heard). Steady. The suggested `--offset-ms 55` was not tried. The spread within a run is 10–394 ms because the test instrument (S&H Pluck Slow Lead) has a slow attack, so it reads as an upper limit |
| **Expect, then confirm** (2026-12-09, `tools/bench_jam.py --tile 3 --rotate --predict`, players 03–05, a different player each round, three-window model trained on 00–02, microphone audio only, in the cloud) | With `--expect` (now on with `--predict`): chord right **68.7% → 71.1%** (settled 76.3% → 78.4%), every style better (rock 83.4 → 86.6, singer-songwriter 83.8 → 86.4, bossa nova 69.7 → 72.4, jazz 53.7 → 55.7, funk 46.9 → 48.4); reported changes per real change 1.91 → 1.77; first bass note of the bar late in round 3: 40.8% → 33.0%; bass root on beat one unchanged (75.8% → 74.9%; round 3 79.2% → 79.3%). Expect boost 1.3 / 1.6: 70.3% / 71.1%. Synthesized strums at 120 BPM (`tests/test_expect.py`): reaction on rounds 2–4 of a 4-bar loop 0.27 → 0.22 s; leaving the loop for a new progression, or changing one bar, no slower. Not heard in Live |

### Chord accuracy (GuitarSet players 04–05, model trained on 00–03)

Scored live-style every 0.1 s, all with the same script. 11-10: the detector as first trained. 11-12: belief filter. 11-13: five networks averaged, pickup recordings added to training, chords of the key favoured.

| | 11-10 | 11-12 | 11-13 | Templates |
|---|---|---|---|---|
| All styles, root + major/minor | 65.9% | 68.5% | **70.2%** | 38% |
| All styles, 0.5 s after a change | 75.1% | 77.4% | **78.7%** | 45% |
| Rock | 79.6% | 81.4% | 82.5% | |
| Singer-songwriter | 82.7% | 84.1% | 85.7% | |
| Bossa nova | 63.4% | 67.6% | 67.6% | |
| Jazz | 57.0% | 58.8% | 62.5% | |
| Funk | 41.6% | 45.3% | 48.0% | |
| Median time to the right chord after a change | 0.38 s | 0.36 s | 0.34 s | |
| Reported changes per real change (1.0 is ideal) | 2.15 | 2.00 | 1.95 | |
| Same takes through the pickup (closer to a guitar plugged into an interface) | | 68.5% | **71.1%** | |

Half a second after a change, rock is 91% and singer-songwriter 95%.

**Dominant sevenths.** When the chord itself is right, a seventh is shown as one 25% of the time and a plain major chord is wrongly shown as a seventh 2% of the time. The threshold is set cautiously on purpose, because a false seventh changes the scale. It cannot affect the figures above.

**These figures are optimistic for music the model has not met.** GuitarSet has 15 chord progressions (three per style) and every player plays all of them, so holding out players still tests on familiar progressions. With one progression of each style also held out:

| Players 04–05, unseen progression | 11-10 | 11-12 | 11-13 |
|---|---|---|---|
| Progression 2: all / settled | 53.6% / 61.0% | 54.5% / 61.3% | not re-run on the real pipeline; about +2 / +2 in simulation |
| Progression 3: all / settled | 64.3% / 76.4% | 66.8% / 78.1% | 69.2% / 80.1% |

`tools/train_chords.py --hold-progression N` and `tools/bench_guitarset.py --progressions N` run this split. Use it for any change that gives the model more context.

The shipped model is trained on all six players, so it has no held-out score of its own.

### What was tried on the classifier (2026-11-12)

Frame-level accuracy on players 04–05 unless stated. Run-to-run noise is about ±0.4.

| Change | Result | Kept |
|---|---|---|
| Baseline (as shipped 2026-11-10) | 66.8 | |
| Narrower pitch resolution (σ 0.25, 0.18 semitone) | 67.5, 66.8 | no |
| 4, 5 or 6 registers instead of 3 | 67.3, 66.8, 65.4 | no |
| Minor chords weighted ×2, ×3 | 66.1, 64.9 | no |
| Larger or deeper network | 65.9–67.1 | no |
| Random tone, level and tuning changes while training | 67.3 | no |
| Extra inputs smoothed over 0.5–2 s | 71–73 on seen progressions, **3–7 points worse on unseen ones** | no: it learns GuitarSet's progressions |
| 57 minutes of synthesized chords added | +2.7, +1.4, −1.1 on the three unseen-progression splits | no: not consistent |
| Five models averaged | +0.4 to +1.4 on four splits | **yes** (11-13) |
| Chords of the key favoured in the belief filter (×4) | +0.6 to +1.3 on four splits, never worse | **yes** (11-13) |
| Pickup recordings as extra training audio | no clear change on microphone audio (−2 to +1); about +3 on pickup audio | **yes** (11-13), for plugged-in guitars |
| Belief filter + 0.07 s smoothing (decision logic) | +2.6 live, also better on unseen progressions | **yes** |

### Shorter windows for the upper registers (2026-12-05)

Idea from the December research (a real-time recognizer that decides on short, recent frames): the bass keeps its 8192-sample window, the two upper registers use the newest 4096 and 2048 samples, so a new chord's upper notes count sooner. The model file records the windows it was trained with and the detector follows it. Run in the cloud on the Mac's GuitarSet microphone audio (**no pickup recordings**, which the cloud could not download), trained on players 00–03, live-style bench on 04–05. The retrained baseline reproduces 70.2% exactly.

| Windows (low, mid, high) | All | Settled | Median / mean reaction | Changes per real change |
|---|---|---|---|---|
| 8192, 8192, 8192 (as now) | 70.2% | 78.9% | 0.35 / 0.49 s | 2.03 |
| 8192, 8192, 4096 | 70.4% | 78.8% | 0.34 / 0.49 s | 2.01 |
| 8192, 4096, 4096 | 71.2% | 79.6% | 0.33 / 0.45 s | 1.94 |
| **8192, 4096, 2048** | **71.5%** | **79.8%** | **0.32 / 0.45 s** | **1.86** |
| 8192, 4096, 1024 | 71.3% | 79.6% | 0.32 / 0.45 s | 1.88 |
| 8192, 2048, 2048 | 67.9% | 76.4% | 0.35 / 0.48 s | 1.70 |

By style for 8192, 4096, 2048 against now: bossa nova 66.7 → 69.5, funk 48.1 → 50.2, rock 83.0 → 83.7, singer-songwriter 85.7 → 86.8, jazz 62.5 → 62.0. On progression 3 held out as well: 69.2% → 69.1%, settled 79.9% → 79.5%, reaction 0.35 / 0.46 s → 0.32 / 0.43 s, changes 1.67 → 1.53. So: faster and steadier, accuracy level on unseen progressions. Per-frame scores in `train_chords.py` drop about a point; the live-style bench, which includes the decision logic, is what counts. **The shipped model is not retrained yet**, because its training also used the pickup recordings; see Known problems. **Re-run on the Mac with the pickup recordings in training (2026-12-09)**, as the shipped model is trained. Players 04–05, one window → 8192/4096/2048. Microphone audio: all 70.2 → 70.7%, settled 78.8 → 79.1%, median reaction 0.34 → 0.34 s, changes 1.96 → 1.85; bossa nova 67.6 → 69.4, funk 48.2 → 48.5, **jazz 62.3 → 60.3** (settled 71.3 → 68.5), rock 82.3 → 83.7, singer-songwriter 85.7 → 86.3. Pickup audio (closest to a guitar plugged in): all 71.1 → 72.1%, settled 79.2 → 79.6%, median reaction 0.33 → 0.30 s, changes 1.98 → 1.94; bossa nova 69.2 → 69.2, funk 48.9 → 51.2, jazz 63.9 → 64.1, rock 82.8 → 83.8, singer-songwriter 86.1 → 87.2. With pickup audio in training the gain on the microphone shrinks and jazz on the microphone loses 2 points, so the shipped model was **not** retrained; the choice is open (see Known problems). Tuning the decision logic alone (hop, belief stay, evidence power, margins) only trades speed for stability: a 1024-sample hop gives a 0.26 s median but 2.8 changes per real change and 2.6 points less settled.

Where the errors are (baseline, per frame): 67% right; 4% right root with the wrong quality; 3% still the previous chord; 5% the relative major or minor (Am heard as C, C as Em). Chords labelled minor are right 48% of the time, major 73%.

## BUILT NOT TESTED
- **`--tuning auto`: following a guitar that is not tuned to A440 (2026-12-08).** Off by default. Measured on synthetic strums and the recorded Live loop pitch-shifted by resampling only (`tests/test_tuning.py`; numbers in History). Not yet run on GuitarSet: on the Mac, `bench_guitarset.py data/guitarset --players 4,5 --model data/guitarset/model_holdout.npz` with and without `--set tuning='"auto"'`, at `--detune 0`, `30` and `-30`. Turn it on by default only if the in-tune score does not drop. Not heard: the band itself stays at A440, so a guitar 30 cents off still sounds out of tune against it; `run` says so in the status line.
- **Everything changed on 2026-11-12 and 11-13 has only been run on recordings and in tests, on Linux, without Live:** the belief filter and retrained model, `--predict`, cutting held notes on a chord change, `render --roles`, and everything in the next six items.
- **`--lead model` (learned lead).** Keeps the contract (in key, in range, monophonic) in tests. Nobody has listened to it. On paper it plays about as many notes as the solos it learned from, lands on chord tones on the beat 55% of the time (the solos: 51%; the rules: 93%), and sits in the lower half of the range.
- **`--feel follow` (now the default) and `--feel answer`.** Tested on synthetic contexts and synthesized strums. With the tap, the level it follows includes whatever else Live is playing.
- **`calibrate --offset-ms`.** The command measures steadily (see Verified); applying the suggested offset has not been heard.
- **`--source midi`.** Chord spelling is tested; no MIDI port has been opened.
- **Seventh chords** in a real jam (measured on GuitarSet only).
- **`--predict` on a real player.** Tried on the virtual guitar and it did not work (see Known problems). Still off by default.
- **Own-note handling with the notes audible: detection works, stopping does not.** See Verified and Known problems. A recorded fixture for it is still to do: the test is in `tests/test_elfjamalong.py` and skips until `tests/fixtures/trio-own-notes-*.wav` + `.mid` exist.
- **Arpeggio role** in Live, and `--split-channels`.
- **`ElfJamAlong.command`** by double-click, and capture by pressing Enter (capture was triggered with `elfjamalong capture`).
- **Audio interface input** with a real guitar. The device path has only opened the MacBook microphone.
- **Link sync.** Link was on in Live for these runs (peers 1) and the notes sit on its grid by the song clock, but nobody has listened to the bar alignment.
- **Logic Pro.** Not tried at all.
- **`--feel follow` / `--feel answer` in Live, `--lead model`, the blind test, the capture to a Live clip and `ElfJamAlong.command` by double-click** were not run in the 2026-11-13 hand-off. The blind-test files are ready in `blindtest/`.

## Known problems
- **Jazz through a microphone is 2 points lower with the three-window model** (60.3% against 62.3% on held-out players), shipped 2026-12-09 at Garth's choice because plugged-in (pickup) audio gains in every style (72.1% against 71.1%, median reaction 0.30 s against 0.33 s).
- **Without `--predict`, on real guitar the first bass note of a bar is the wrong root five times in six (2026-11-16).** With form memory and a repeating progression it is right about half the time (rock and singer-songwriter four in five); first time through, still mostly wrong; funk and jazz still weak. The detector needs about a third of a second, and the notes of beat one are chosen before that. Detector accuracy hardly changes it (rock: 92% settled, 18% on beat one); knowing the progression does. See Verified, and ROADMAP M3.
- **Nine source and test files are changed and not committed (2026-11-16).** They hold the loop fix below, the 16-bar loop limit, four review fixes and five new tests. Until they are committed and heard, the committed program is the one described on 2026-11-13.
- **Through the tap, the voices do not stop when the guitar does, and the detector cannot be fixed to tell (2026-11-13).** Trio, tap, ElfJamAlong track audible: after the guitar clip stopped, the engine kept playing for the whole watch (119 note-ons in 14.9 s; offline replay of a recording, `tests/fixtures/trio-tap-stop.*`, never goes inactive). The trio is as loud as the guitar in the tap, and nothing separates the two: with and without the guitar the share of energy outside our own harmonics is the same (median 0.27 vs 0.28), the level differs by 2 dB, the model's confidence is the same. So the 4 s tail cannot be made to work on this signal by a threshold; `test_recorded_tap_goes_inactive_after_the_guitar_stops` is an expected failure that documents it. **Through a Link Audio channel of the guitar track alone it works:** the last note-on came 6.1 s after the stop command (about a bar for Live's launch quantisation, plus the 4 s tail), 0 note-ons in the next 8 s, no stuck notes. `run` now prints a note about this when `--source live`. Ideas not tried: subtract the `Live/ElfJamAlong` Link Audio channel from the tap, or duck our own voices briefly and see how much the level falls.
- **`--predict` did not work on the virtual guitar loop.** 100 s (about six rounds): the first bass note of the bar was the previous chord's root in 42 of 48 bars (the six others are the Am to Am repeat); the status line ended on "loop 1 bars" once the guitar stopped. The 8-bar loop lock the hand-off expects ("loop 8 bars") was not seen at the end, and the run did not log when it came or went. Left off. **Cause found 2026-11-16:** the two bars of Am at the loop's seam were taken for a one-bar loop, and breaking it wiped the tracker's memory, so two whole rounds were never there to compare. The working tree keeps the memory and locks on the recording (see Verified); not committed, not heard. **Replaced by form memory the same day** (see Verified): it expects from two bars into the second round, tolerates a bar that differs, and no longer back-fills skipped steps (review finding 8 fixed). Measured in Live on 2026-11-16 (see Verified): it works as on the bench. Still to do: listen to it, then make it the default.
- **A track armed with MIDI From "All Ins" plays ElfJamAlong's own notes** (it listens to the ElfJamAlong port). With the guitar stand-in armed like that the detector heard itself: 38–64% right and the voices never stopped. Disarmed it, and the 92% above followed. Keep only the ElfJamAlong track armed, or set the guitar track's MIDI From to No Input.
- **Muse's code review** (`docs/handoff-2026-11-13/muse-code-review.md`, 15 findings, 7 confirmed by the reviewer running something and 7 from reading, 1 more partly): no guard against a second `run` on the same port and pid file; no MIDI channel range check; MIDI input chords do not update on note-off and ignore the sustain pedal; `calibrate` can read a previous note's tail as the attack; captured notes keep their full length when cut short; own-note masking has no count per pitch; the Link helper can hang on a silent channel. The lead re-ran none of them. **2026-11-16:** four are fixed in the working tree, not committed: the channel range for `run` and `demo` (2), captured note lengths (5), a count per pitch for own notes (6), a lock around the own-note table (12). **2026-12-05:** a second `run` or `calibrate` is refused while one is alive, and an instance no longer deletes another's pid file (1); a helper waiting for audio says so, and is stopped on Ctrl-C or a failed start (9, and `calibrate`'s prompt is inside its cleanup); a stray stderr line from a helper is shown, not fatal (14). Finding 13 (half-typed line blocks capture) checked and not a bug: a terminal reports input to `select` only once a whole line is typed; a test pins that. The other seven are open; the list is in docs/AUDIT_2026-11-16.md, section 7.
- **Minor chords** are the weak spot on real guitar: heard as the major on the same root (Fm as F) or as the relative major (F♯m as A).
- **Sevenths are mostly missed** (one in four shown), by choice of a cautious threshold.
- **The learned lead tends to repeat notes** when left to itself (40% of moves against 18% in the solos); a fixed damping factor corrects it. A sign the model is small for the job.
- **The benchmark flatters the model** on progressions it has met (see above).
- **Funk and jazz** are weak: muted strums, sparse voicings and seventh chords.
- **Reaction time** is about 0.27 s on the virtual guitar loop. A new chord's first two sixteenths at 120 BPM are still played over the old chord, unless `--predict` is on and the progression has repeated.
- **Early key estimates wander** for the first few bars.
- **Real excerpt through Live** (C–G–Am–Em–F–C–F–G) was mostly followed but reported chords that were not there (D, A). That player is in the training data, so this is a demonstration, not a test.
- **Creating a MIDI track in Live un-arms the ElfJamAlong track**, and the AbletonMCP bridge cannot re-arm it. Setting the track's Monitor to In avoids the problem.
- **macOS only**, and the tap needs 14.4+.

## Open decisions
1. **Sell, or personal use?** Decides whether Ableton Link can stay and how careful to be with training data. (Garth, 2026-11-09: "most likely sell", then "what if i just want it for personal".)
2. **Plugin form.** Max for Live device first, or straight to AU/VST3?
3. **What music trains the melody model.** Needs MIDI the owner has the right to use.
4. **Licence for the public GitHub repo.** None chosen yet.

## History
- **2026-12-09** — Survey: Google's Magenta RealTime 3 (8 December) listens to a live instrument and plays along as audio, predicting 320 ms ahead; noted in the research doc. Expect, then confirm (ROADMAP M3): with `--predict`, the detector is told the chord the form memory expects and believes it on less evidence (`ChordDetector.expect`, `Engine(expect=...)`, `run --expect on|off`, on by default). Jam bench: chord right 68.7% → 71.1%, fewer flips, fewer late bass entries; beat-one bass unchanged. Three tests in `tests/test_expect.py`. Not heard in Live.
- **2026-12-09** — Shipped the three-window chord model (8192/4096/2048), trained on microphone and pickup audio of all six players. Own-note masks: wide for the chord, narrow for the activity check.
- **2026-12-08** — Tuning (from the December research report: the best open live chord recognizer, Rubato, breaks down beyond about 25 cents off). Measured first: with the pitch map fixed at A440, the recorded Live loop read 85% right in tune, **60% at 40 cents sharp and 0% at 50**; synthetic strums 85% → **26% at 40 cents sharp**. Flat was better tolerated (still 77% at 50 cents flat on the loop). Built `ChordDetector(tuning="auto")` and `run --tuning auto|off|CENTS`: the estimate lands within 2 cents of the true shift from 50 flat to 40 sharp, and accuracy stays 82–85% across that whole range (loop and synthetic). At 50 cents the nearest semitone is a toss-up and it picks the one above. In tune it reads +1 cent and leaves the map alone. `bench_guitarset.py --detune CENTS` added for the held-out check on the Mac. 11 tests. Off by default until that check is done.
- **2026-12-05** — Research pass on what's new since November (Claude Doc "ElfJamAlong research: what's new since November"). Shorter windows for the upper registers: `ChromaBands(band_fft=...)`, `train_chords.py --band-fft`, the window sizes stored in the model file. 8192/4096/2048 beats one window on held-out players (70.2% → 71.5%, median reaction 0.35 → 0.32 s, fewer flips), level on an unseen progression. Shipped model not retrained (needs the pickup audio). Four tests in `tests/test_band_windows.py`.
- **2026-12-05** — Review findings that can spoil a session: single-instance guard (1), helper start-up that waits visibly and cleans up (9, 14), finding 13 shown not to be a bug. Seven tests in `tests/test_cli_session.py`; 79 passed, 2 skipped, 1 expected failure on Linux. Not run on the Mac or with Live.
- **2026-11-17** — Bass hedge (ROADMAP M3, "play safe when unsure" and "catch up"): with `--predict` and nothing expected, the bass rests on beat one and comes in on the root as soon as a new chord is heard, by beat two at the latest. Wrong first notes of the bar fall from 42% to 18% on a single pass, at the cost of a late bass in most bars the first time through. On by default; `--bass-hedge off` restores beat one. `Context.expected` added. Not listened to.
- **2026-11-17** — `predict = true` in the saved settings (`elfjamalong.toml`), at Garth's request. The `--predict` flag itself still defaults to off for anyone without that file. Not yet listened to.
- **2026-11-16** — Form memory run in Live against the Virtual strummer loop over Link Audio, following and with `--predict` (`tools/live_check/analyze_bars.py`, new). Bar-one bass roots: following 1/8 per pass; predicting 7/8 on pass 2, then 8/8. Not listened to; `predict` still off by default.
- **2026-11-16** — Form memory (`loop.py` rewritten; ROADMAP M3). On GuitarSet with a different player each round, bass root on beat one in round 3: 16.6% following → 53.2% (rock 78.6%, singer-songwriter 81.6%); lead notes in scale unchanged. Five tracker tests added or changed (12-bar blues, a verse after a chorus, misheard rounds outvoted, skipped steps); 72 passed. Not heard in Live.
- **2026-11-16** — Audit (docs/AUDIT_2026-11-16.md). Read the code and documents, ran the tests, and added two benches that score the notes played against the chords really played (`tools/bench_jam.py`, `tools/bench_loop.py`). Found: bass on beat one is the true root 16% of the time on real guitar and 100% with the true chords; `--predict` works on the recorded loop in the uncommitted working tree and not as committed; its 8-bar limit makes it useless on GuitarSet's longer progressions. Tried letting the belief change only just after a beat: no gain. Research pass added to docs/RESEARCH_2026-11.md. ROADMAP.md re-ordered around knowing what comes next; docs/TARGET_ARCHITECTURE.md written. Nothing heard, nothing committed. Later the same day, M3 started: `MAX_BARS` 8 → 16 in `loop.py` (tests still 68 passed; the Live-loop bench still 8 of 8); `bench_jam.py` gained `--rotate` and a fix for the last bar line; `train_chords.py` gained `--test-from`. Form memory was designed (docs/TARGET_ARCHITECTURE.md, part 2, build notes) and **not built**. A run in Live with `--predict` was agreed and **not done**.
- **2026-11-13** — Saved default is now `source = "link"`, `link-channel = "guitar"` (your audio track named guitar). The test track in the open Live set was renamed from "Guitar stand-in" to "Virtual strummer" so that "guitar" matches only the real one; to run the virtual loop, use `--link-channel strummer`. Started with the new default: it listened to `Live/guitar`. Not run with a real guitar.
- **2026-11-13** — Hand-off run on the Mac with Live (docs/MUSE_HANDOFF.md). Built the virtual guitar track in the open Live set. Measured with `tools/live_check/`: tap and Link Audio follow the loop at about 92% once settled; Live sends one Link Audio channel per track; linktap builds on macOS; calibrate steady at 55 ms; notes on the grid. Found: voices keep playing through the tap after the guitar stops (recorded as a fixture and an expected-failure test; Link Audio stops cleanly); `--predict` ineffective; armed track with All Ins feeds back. Muse (muse.ai desktop app) ran four subagents in parallel (build, blind-test rendering, own-notes test, code review); the lead re-ran the build and the tests. Not done: feel, learned-lead listening, the 16-bar own-notes recording, double-click launcher.
- **2026-11-09** — Research; first prototype (chord templates, rule-based lead, Link, virtual MIDI port). Demo heard in Live. Driverless Live tap. Own-note cancellation. Virtual guitar track.
- **2026-11-09** — Bass and arpeggio roles, capture to file and Live clip, saved settings, launcher. Cancellation reworked after it hurt detection with the bass on.
- **2026-11-11** — Research pass on May–November 2026 (docs/RESEARCH_2026-11.md): Link Audio in Live 12.4 may replace the tap; roadmap updated; session prompt written (docs/SESSION_PROMPT.md).
- **2026-11-13** — Detector: five networks averaged, pickup recordings in training, key-aware belief (68.5% → 70.2% on unseen players; 71.1% on pickup audio), dominant-seventh flag. Playing: energy following, answer mode, lead approaches the next chord, presets. Learned lead from GuitarSet solos (`--lead model`). New inputs: Link Audio (`--source link`, C++ helper) and MIDI keyboard (`--source midi`). `calibrate` command. Not done: the plugin (M6), anything needing Live or a guitar.
- **2026-11-12** — Code review and fixes (held notes cut on a chord change, all-notes-off on every channel, chord names like G7 accepted, unknown settings reported, `render --roles`). Classifier experiments: no feature or size change helped; found the benchmark shares progressions between train and test. Belief filter in the detector: 65.9% → 68.5% on unseen players. Loop prediction (`--predict`). Research additions in docs/RESEARCH_2026-11.md.
- **2026-11-10** — GuitarSet benchmark showed 41% on real guitar. Trained chord classifier: 38% → 67% on held-out players. Renamed JamAlong → ElfJamAlong. These four documents written.
