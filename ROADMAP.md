# ElfJamAlong — Roadmap

Order matters: each milestone makes the next one worth doing. Nothing here is a date.

Revised 2026-11-16 after an audit ([docs/AUDIT_2026-11-16.md](docs/AUDIT_2026-11-16.md)). Where the design is heading: [docs/TARGET_ARCHITECTURE.md](docs/TARGET_ARCHITECTURE.md). Outside work that shaped the plan: [docs/RESEARCH_2026-11.md](docs/RESEARCH_2026-11.md).

## The order of work now

Milestone numbers are kept so that other documents still point to the right place. The order to work in is:

1. **Land and hear what is built** (first part of M2)
2. **E — The jam bench** as the gate for everything after
3. **M3 — Know what comes next.** The largest gain there is.
4. **M2 — A better listener** (second part)
5. **M4 — A learned player**
6. **M5 — Play like a band**
7. **M6 — A plugin** (earlier if the decision is to sell)

**Why.** Measured on real guitar, the detector is right 70% of the time, but the bass note on beat one is the right root 16% of the time; with the true chords it is 100%. The chord is known a third of a second after it is played, and by then the notes of beat one have been chosen. A better detector barely moves that number. Expecting the chord does: on the loop recorded from Live, prediction takes it from 1 in 8 to 8 in 8.

## M0 — Prototype ✅
Terminal program: chord and key detection, rule-based lead, Link clock, virtual MIDI port, demo and render commands.

## M1 — Hear the DAW, keep the good bits ✅
Driverless tap of Live's output, own-note handling, bass and arpeggio roles, capture to MIDI file and Live clip, saved settings, launcher.

## E — Evidence: the jam bench (new)
Judge what comes out of the MIDI port against what the guitarist really played.

- ✅ `tools/bench_jam.py`: GuitarSet excerpts through the whole chain, every note scored against the true chord; following or predicting; excerpts repeated so progressions come round (2026-11-16).
- ✅ `bench_jam.py --tile 3 --rotate`: each round is a different player's take of the same chart, so a repeat is tested the way a person repeats, not as the same recording three times (2026-11-16). `tools/train_chords.py --test-from 3` trains the model those three players need.
- ✅ `tools/bench_loop.py`: the loop recorded from Live, bar-one bass notes per pass, with and without prediction (2026-11-16).
- ◐ The first numbers are in STATUS.md (2026-11-16). Still to do: re-run them for every change to listening or playing, next to the detector benchmark.
- ☐ Add what the benches cannot see yet: how long until the voices stop after the guitar does; how fast prediction lets go when the player leaves the form; held-out progressions.
- ☐ A real session of the owner's guitar as a fixture, with its chords written down, so the bench has one recording that is not GuitarSet.
- ☐ Split `tests/test_elfjamalong.py` by subject, and run the tests on every push.

**Done when:** no change to the detector, the tracker or a generator is kept without its bench numbers before and after.

## M2 — Real guitar (in progress)
The detector must be trusted before anything is built on it.

**First: land and hear.**
- ☐ **Commit the working tree** (nine files: four review findings fixed, the loop-memory fix, new tests) and bring STATUS.md and ARCHITECTURE.md up to date.
- ☐ Fix the review findings that can spoil a session: a second `run` on the same port (1), a helper hanging on a silent channel (9), a half-typed line blocking capture (13), the tracker back-filling skipped steps (8).
- ☐ Play it with a real guitar through an interface or Link Audio. Record the session as a test fixture.
- ☐ Close out every BUILT NOT TESTED item in STATUS.md, and judge the blind test in `blindtest/`.
- ◐ **Link Audio input.** Heard working with the virtual guitar; it is the saved default. Still to do: a real guitar through Live.
- ✅ GuitarSet benchmark and a trained chord classifier; belief filter; five networks averaged; pickup recordings; chords of the key favoured; latency calibration.

**Then: a better listener.** Other audio first, then what the model may say, then how fast.
- ☐ **Guitar-TECHS chords** (2 h 40 min, electric guitar, direct and amplified, CC BY 4.0). Isolated chords, so nothing to memorise. Also the first test on electric guitar: hold one of its two players out.
- ☐ **The owner's own guitar, labelled by its own loops.** After a few rounds, the chord at each place in the loop is what most rounds agreed on. Log sessions, label them this way, add them to training.
- ☐ **Context trained on shuffled audio.** Re-splice labelled audio at chord boundaries in random order, then give the model half a second of history. (Longer inputs gained 4 to 6 points before, and lost them on unseen progressions because they learned the order.)
- ☐ **Power chords** as their own answer (root and fifth, no third), then sus4. `Chord` gains a quality; the scale for a power chord comes from the key.
- ☐ **Probabilities that mean what they say** (a temperature fitted on held-out players). M3 needs them.
- ☐ **Shorter windows for the upper registers**, the long one kept for the bass. Aim: median reaction 0.25 s (now 0.34 s).
- ◐ **A teacher.** Label unlabelled guitar audio with a large offline chord model and train on that (the DAFx26 method). Read the teacher's licence first. **Tooling built 2026-12-09:** lv-chordia (MIT) as the teacher, `tools/teacher_label.py`, `train_chords.py --teacher-labels` and `--extra`. Next: on the Mac, score the teacher on GuitarSet, then train on its labels against held-out players, then add your own takes.
- ☐ Score against what was played as well as the lead sheet (GuitarSet has both), to see how much of the jazz and bossa nova error is the labels.
- ◐ Dominant sevenths are detected and used for the scale.
- ◐ **A guitar not tuned to A440** (2026-12-08): `--tuning auto` follows it on synthetic and pitch-shifted audio (40 cents sharp: 26–60% → 82–85%). Still to do: the held-out GuitarSet check with `bench_guitarset.py --detune`, then on by default.
- ✗ Letting the belief change only just after a beat: tried 2026-11-16, no gain (70.1% against 69.7%).

**Done when:** on held-out GuitarSet rock and singer-songwriter excerpts, 90% correct half a second after a change (met on unseen players: 92% and 95%); **and** every unseen-progression split is 8 points better than on 2026-11-13; **and** minor chords are within 10 points of major (now 48% against 73%); **and** a held-out electric guitar player has a score at all; **and** a real-guitar session through Live has been heard and recorded.

## M3 — Know what comes next
A player is judged where the chord changes. Expect the change, commit when sure, play safe when not, correct at once when wrong. Design: TARGET_ARCHITECTURE.md, parts 2 to 4.

- ✅ Detect a loop and remember the progression (`--predict`). In the working tree it locks onto the recorded 8-bar loop and puts every bar-one bass note on the right root from the third pass; as committed it never locked.
- ✅ Give generators the next chord; fall back to following when the player leaves the loop.
- ◐ **Hear it in Live, then make it the default.** Measured in Live 2026-11-16: bar-one bass roots 1/8 following, 8/8 predicting from the third pass (7/8 on the second). `predict = true` is now the saved default in `elfjamalong.toml` (2026-11-17), at the owner's request, before listening.
- ✅ **Loops up to 16 bars** (2026-11-16, working tree, not committed). Third round on GuitarSet's 11 to 15 bar progressions, bass root on beat one: 16% → **27%** with a different player each round (rock 45%, singer-songwriter 44%, funk and jazz unchanged at 14% and 13%); 57% when the same take repeats.
- ✅ **Form memory** (2026-11-16, not heard). Round 3, different player each round: bass root on beat one 53.2% (rock 78.6%, singer-songwriter 81.6%), from 16.6% following; round 2: 45.6%. The Live loop is expected from its second pass (7 of 8). Was: Replace the exact-loop test, which needs two whole rounds to agree on 85% of sixteenths and so fails between two different performances. Half-bar slots, each holding the chord heard there; find earlier places where the last two bars or more looked like the last two bars now; let them vote on what comes next. Starts expecting in the second round, not the third; covers a 12-bar blues, a verse that comes back, a round with one chord changed. **Designed, not built: the build notes are in TARGET_ARCHITECTURE.md, part 2.**
- ☐ **A forecast, not a chord.** `Harmony.at(step)` gives candidate chords with probabilities from four bars back to two bars ahead. `Context` keeps its present fields and gains this one.
- ◐ **Play safe when unsure, and catch up** (bass, 2026-11-17). With nothing expected the bass rests on beat one and comes in on the root once the new chord is heard, by beat two at the latest (`--bass-hedge`, on). Wrong first bass notes of the bar: 42% → 18% on a single pass; the cost is a late entry in most bars the first time through. **Listen to it: whether a bass that skips the downbeat sounds better than a wrong one is the owner's call.** Still to do: the lead keeps long notes away from an uncertain bar line; candidates with probabilities (the next item) would let the bass play when it is fairly sure instead of always waiting.
- ☐ **Expect, then confirm.** Feed the forecast to the detector's belief at the sixteenths where a change is expected, so an expected chord needs less evidence.
- ☐ **First time through.** What usually follows this chord in this key, from a chord corpus whose licence allows it. Low weight; keep it only if the bench shows a gain.
- ☐ **Commit late.** Players write a few sixteenths ahead; the engine commits each note one tick before it sounds and replaces the rest when the forecast changes. Also what lets a slow model play on time (the StreamMUSE approach).
- ☐ Show the expected next chord in the status line.

**Done when**, on `tools/bench_jam.py --tile 3 --rotate --predict` with players the chord model has not heard:
- third round of a repeated progression: the bass on beat one is the root **85%** of the time in rock and singer-songwriter and **65%** over all styles (now 79%, 82% and 53% with form memory; 17% following);
- first time through: the bass on beat one is a tone of the true chord **65%** of the time (now 55% on a single pass with form memory; 48% following);
- lead notes outside the true scale are no more frequent than when following (now 6 in 100);
- and on a real looping session in Live the first note of each bar is heard over the new chord.

## M4 — A learned player
Replace the rule-based lead, then the bass, behind the same interface. Design: TARGET_ARCHITECTURE.md, part 3.

- ✅ First dataset and first model: GuitarSet's solos, a small network, `--lead model`. Keeps the contract; predicts unseen players better than a baseline.
- ☐ **Listen to it.** Judge the ten pairs in `blindtest/` before anything else here. If the rules win, the items below are the reasons to expect a different result, not more of the same.
- ☐ **Train under the conditions it will meet.** Pass the true chord chart through a simulation of the detector (its measured lag, confusions and blips) and score the model against what the soloist played over the true chords. It is trained on perfect chords today and never sees one at run time.
- ☐ **Bars of memory, not half a bar.** A step-per-sixteenth model that sees two to four bars of itself, the forecast for the next bar, the player's strum pattern and its place in the form. Train on its own output too, which is the cure for the repeated notes that a damping factor hides today.
- ☐ **A training framework** (PyTorch or MLX) as a development dependency; weights exported to `.npz`; numpy at run time as now.
- ☐ **The owner's material.** Every capture is a bar the owner chose to keep: log them and train on them. Then "play like these MIDI files of mine".
- ☐ More music whose licence allows it. PDMX (public-domain scores; use the subset without licence conflicts) for general melodic and bass sense. POP909 is MIT-licensed but its songs are commercial pop.
- ☐ Bass before lead: predict the bass, then the lead given the bass.
- ☐ Velocity and timing learned, not set by rule.
- ☐ Later: reward-based tuning against the true harmony and a teacher that sees ahead (the ReaLchords recipe).
- ☐ Style selection.

**Done when:** in a blind comparison on ten progressions the owner prefers the model, and on the jam bench its wrong notes against the truth are no more frequent than the rules'.

## M5 — Play like a band
- ✅ React to how the player plays: louder guitar → louder, busier lead and bass (`--feel follow`, the default).
- ✅ Call and response at the level of sixteenths (`--feel answer`).
- ✅ Role presets (`--preset solo|duo|trio`).
- ☐ Feel: swing, and a few milliseconds of give in the timing. Then triplets and 3/4, which need `STEPS_PER_BAR` to be a setting.
- ☐ Trade phrases, not sixteenths: hear that the player has finished a phrase, answer for as long, hand back.
- ☐ Endings and starts: the player slows or stops on the tonic, land with them; a count-in or a first strum, come in on the next bar.
- ☐ Riffs: when the guitar plays single notes, take the harmony from the notes of the last bar, and keep out of the guitar's register.
- ☐ Keep long lead notes off the fourth over a major chord (7 lead notes in 100 are such "avoid notes" even with perfect chords).
- ☐ Optional sound source: send the detected chords to Magenta RealTime 2 as MIDI and let it play the band as audio.
- ☐ Drums: follow ElfBeats over ElfSync, or leave drums to it entirely.

## M6 — A plugin
A terminal program is not something others will install.

- ☐ **Max for Live device** on the guitar track: audio in from the track, tempo from Live, MIDI out to any track.
- ☐ Then **AU / VST3** for Logic and other hosts. A rewrite of the real-time path (C++ or Rust); the Python stays as the research bench. Listening and playing run on a worker thread and the audio thread only passes audio in and committed notes out, so the models do not have to be safe on the audio thread. Measure inside a loaded session: a 2026 benchmark found that timings taken alone mislead.
- ☐ Capture as a drag-out MIDI clip.
- Since Link Audio gives the guitar track alone, the plugin no longer has to come first to fix own notes and stopping. Its remaining reasons are other people installing it and the Link licence, both of which hang on "sell or personal".

**Done when:** a musician who has never seen a terminal can drop it on a track and jam.

## Later, maybe
- ✅ MIDI keyboard as input (`--source midi`). Piano audio would need its own training data.
- Windows.
- Logic Pro verified end to end.
- A standalone app with a small window instead of a terminal.

## Not planned
- Generating audio.
- Generating whole songs from a text prompt.
- Cloud inference. It has to run locally, in real time.
- A large pretrained audio model, or Basic Pitch, as the live listener: neither works on a third of a second of audio. As an offline teacher, yes.
