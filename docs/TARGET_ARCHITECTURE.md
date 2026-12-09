# ElfJamAlong — Target architecture

Where the design is heading, and why. [ARCHITECTURE.md](../ARCHITECTURE.md) describes what is built; this describes what to build toward. Written 2026-11-16 from [the audit](AUDIT_2026-11-16.md). **None of this is built** unless it says so. Sizes and timings marked *expected* are estimates to be measured, not results.

## The one idea

Today ElfJamAlong **reads** the harmony and plays over the reading. The reading arrives a third of a second after the chord, which is after the notes of beat one have been chosen. Measured on real guitar, the bass on beat one is the right root 16% of the time; with the true chords it is 100%.

A good accompanist does not read faster. They **expect** the next chord, commit when sure, play something safe when not, and correct at once when wrong. The target design does the same: harmony is a **forecast with probabilities** on the sixteenth-note grid, running from the recent past to two bars ahead, and everything that plays, plays against the forecast.

## Shape

```
 guitar alone ──► Listener ──► evidence per frame (chord probabilities, onsets, level, kind of playing)
 (Link Audio, or                      │
  the plugin's input)                 ▼
 session clock ─────────────► Harmony model ◄──── form memory (this session)
        │                             │      ◄──── progression prior (what usually follows)
        │                             ▼
        │                     HarmonyTimeline: for each sixteenth, past to +2 bars:
        │                     candidate chords with probabilities, key, where it came from
        │                             │                         │
        │                             ▼                         └──► back to the Listener as its prior
        │                         Players (bass, lead, arp): plan a few steps ahead, hedge when unsure
        │                             │
        └────────────────────► Scheduler: commits each note at the last moment, revises the rest
                                      │
                                      ├──► MIDI out
                                      └──► session log ──► capture, the bench, training data
```

Five parts, each behind an interface, each replaceable on its own. Non-negotiable 6 (generators are swappable) is kept and widened: the listener, the harmony model and each player can each be rules or a trained model.

## 1. Listener: evidence, not decisions

**Job.** Turn audio frames into what was heard, with honest probabilities. It no longer decides "the chord is G"; the harmony model does.

**Output per frame.**
- probabilities over a chord vocabulary: the 24 triads, plus **power chords** (root and fifth, no third), sus4, and a seventh marking; later, the bass note
- onset strength and level (as now)
- kind of playing: strummed chords, a single-note line, muted strums, silence

**How it gets better** (in order of expected value):
1. **Other audio.** Guitar-TECHS chords: 2 h 40 min of isolated three- and four-note chords on electric guitar, recorded direct, through amplifiers and through two microphones, with the notes of every string, CC BY 4.0. Isolated chords contain no progression, so they cannot teach the model GuitarSet's 15.
2. **The owner's own guitar, labelled by its own loops.** Once a loop has gone round several times, the chord at each position is whatever most rounds agreed on. That labels every frame of the session, on the instrument and hands that matter most, at no cost and with no licence question.
3. **A large offline model as teacher.** Label many hours of unlabelled guitar with a strong chord recogniser that is allowed to see the whole file, then train the small causal model on those labels (the DAFx26 method). The teacher's licence must be read first.
4. **Context without progressions.** Cut labelled audio at chord boundaries and re-splice it in random order. The model can then be given half a second of history, which helped by 4 to 6 points before on progressions it had seen, without a progression to memorise.
5. **A shorter window for the upper registers.** Keep 8192 samples for 75–220 Hz, use 4096 and 2048 above. The bass register sets the root, but thirds and fifths would show up sooner.
6. **Calibration.** A temperature fitted on held-out players, so that "0.8" means right four times in five. The harmony model depends on it.

**Size.** A few tens of thousands of numbers, evaluated in numpy at frame rate. The present model costs 0.07 ms a frame; ten times that is still nothing (*expected*).

**Not this way.** Basic Pitch and NeuralNote need more than a second of audio and track notes backwards in time. Large pretrained audio models are neither causal nor small. Both are for the offline teacher, not the live listener.

## 2. Harmony model: the chart

**Job.** Own the belief about harmony, past, present and future. This merges two things that exist apart today: the belief filter inside `ChordDetector` and `ProgressionTracker`.

**Interface.**

```python
@dataclass(frozen=True)
class Forecast:
    chords: tuple[tuple[Chord, float], ...]  # candidates, most likely first; probabilities sum to 1
    key: Key | None
    source: str                              # "heard" | "form" | "prior"

class Harmony(Protocol):
    def at(self, step: int) -> Forecast | None: ...   # any sixteenth from 4 bars back to 2 bars ahead; None = nobody is playing
```

`Context` keeps `chord`, `key` and `next_chord` (the top candidates), so every existing generator works unchanged, and gains `harmony` for those that can use more.

**Inside.**
- **Belief over now.** As today: evidence from the listener multiplied into a belief that leaks from frame to frame. New: at the sixteenths where the forecast expects a change, the belief leaks toward the expected chord. An expected chord is then confirmed on less evidence, and an unexpected one still wins on the evidence, as now.
- **Form memory.** The session is kept as a row of half-bar slots, each holding what was heard there. To forecast the next slot, find the earlier places where the last few slots looked like the last few now, longest match first, and see what followed. A loop is the simplest case; a 12-bar blues, a verse that returns after a chorus, and a round with one chord changed are the same mechanism with shorter matches. The answer is a distribution: three earlier rounds that agree give near certainty, a single weak match gives a hint. There is no ceiling of 8 bars and no all-or-nothing test. (This is the idea behind variable-order prediction, as in Pachet's Continuator; cited from memory, not re-read.)
- **Progression prior.** For the first time through, when memory has nothing: what usually follows this chord in this key. A table of chord-to-chord counts in key-relative terms, from a chord corpus whose licence allows it (Chordonomicon is the candidate; its dataset card says MIT, the source of its charts has not been checked). Low weight, and expected to help less than memory; the bench will say.
- **Lag.** As today, the delay between a change and its report is estimated from where changes were heard, and the memory is stored already shifted.
- **Leaving.** The rule that exists stays: when what is heard stops fitting the forecast, follow what is heard at once.

### Form memory: build notes (built 2026-11-16 in `loop.py`)

**As built, it differs from the notes below in three places:** the newest slot need not match; a match ends only after more than two differing slots in a row (one bar) or more than `2 + matched // 8` in all; and it looks back 32 bars. A looser tolerance (two bars) measured within a point and was not kept. Results are in STATUS.md.

For whoever builds it next. Keep the class and its interface (`ProgressionTracker.update(step, heard) -> (chord to play over, next bar's chord or None)`, `reset()`, `loop_steps`), so the engine and the command line need no change. Thresholds below were chosen by reasoning, not by measurement.

1. **Record.** `heard[step]` as now. Steps nobody asked about get the previous chord, not the new one (review finding 8).
2. **Slots.** A slot is 8 sixteenths. The lag in steps is the median of `step % 8` over the last 16 heard changes (ignoring values above 5), else `round(lag_s * tempo / 60 * 4)`, kept between 0 and 5.
3. **Token of slot q:** the chord heard most over steps `[8q + lag, 8q + 8 + lag)`, a tie going to the later one. Final when that window is complete, provisional before. *Why:* the present rule plays "what was heard at this step last round, shifted by the usual lag". Reaction time varies from 0.2 to 0.6 s from one change to the next, so for about half of all changes that step still holds the old chord. A majority over the half bar does not have that problem.
4. **Candidates,** at the first step of each slot q. For every offset D of 2, 4, … up to 64 slots (32 bars), walk back from slot q−1 comparing `token[a]` with `token[a − D]`. The newest slot must match. Older slots may differ now and then: stop at two misses in a row or when misses exceed `1 + matched // 8`. Count `matched` slots and `changes` (two neighbouring matched slots with different tokens: a chord change that happened at both places). Accept D when `matched >= 4` and `changes >= 1`. A held chord has no changes and so expects nothing, which costs nothing, because following is right while a chord is held.
5. **Vote.** Each accepted D votes for `token[q − D]` with weight `min(changes, 8)`. Expect the winner if it holds more than half the weight; otherwise expect nothing and follow. The same vote for the first slot of the next bar gives `next_chord`. `loop_steps` is 8 times the smallest D among the heaviest that voted for the winner. With three or more earlier rounds this is a majority over rounds, so one misheard round is outvoted.
6. **Each step of the slot,** with P expected: answer P if what is heard is P, or if it is still the chord that was heard as the slot began and the slot is no more than `lag + 2` steps old (the detector has not caught up yet). Otherwise answer what is heard, at once, and count a miss; after `max(3, 0.35 s)` misses drop the expectation until the next slot.
7. **Tests** (`tests/test_elfjamalong.py`). Two change on purpose: `test_loop_is_predicted_after_two_rounds_and_not_before` (following now ends at step 96, two bars into the second round, not at 127) and `test_a_held_chord_is_not_a_reason_to_react_late` (`loop_steps` is `None`; the prompt change must still hold). The other tracker tests should pass as they are. Add: rounds with different random misreadings still expect the right chord; a 12-bar form; a verse that returns after a chorus; skipped steps are not filled with the new chord.
8. **Measure.** `tools/bench_loop.py`: the second pass should reach about 7 of 8 (now 1 of 8) and later passes stay 8 of 8. `tools/bench_jam.py … --players 3,4,5 --tile 3 --rotate --predict`: bass root on beat one is now 16.9% in round two and 27.2% in round three; lead notes inside the true scale are 94.7% in round three and must not fall. Do not tune more than a setting or two on those three players.
9. **Then Live** (agreed with Garth, not done). Live was open with the bridge answering at 117 BPM. `tools/live_check/measure.py OUT.json --run-args "--source link --link-channel strummer --preset duo --split-channels --predict" --seconds 100` fires the virtual guitar clip (track 4, slot 0) and logs the chords heard, the notes sent and Live's song time. What is missing is a script that takes each bar's first bass note from that log (second channel with `--split-channels`) and compares it with the loop's chord, pass by pass, as `bench_loop.py` does offline.

**Cost.** A session is a few hundred slots. Matching is a loop over them once per sixteenth.

## 3. Players: plan ahead, hedge when unsure

**Job.** Each voice proposes notes for the next few sixteenths against the forecast.

**Rules first** (no model needed, and the bench can score each):
- **Bass on beat one.** Take the pitch class with the highest expected fit over the forecast's candidates (root best, then fifth, then third). If the best is still poor, hold the previous note or wait an eighth and enter when the chord is confirmed. Players do exactly this.
- **Catch-up.** When the belief settles on a chord the voice did not expect, the bass moves to its root on the next eighth instead of sitting on the old one.
- **Lead across the bar line.** No long note starting in the sixteenth before or the two after an uncertain change; prefer tones common to the candidates. Long notes avoid the fourth over a major chord.
- **Feel.** Swing and a few milliseconds of give in the timing; triplets and 3/4 once `STEPS_PER_BAR` is a setting and not a constant.

**Then a learned player** behind the same interface.
- **Shape.** One step per sixteenth (the shape BEAT argues for), causal. Inputs per step: bar position and, once known, position in the form; the forecast for now and the next bar (top candidates and their probabilities, relative to the key); the player's energy and strum pattern over the last bar; this voice's last two to four bars; the other voice's last bar. Outputs: start a note or not, pitch, length, velocity.
- **Order.** Bass first, then the lead given the bass (the ordering one study found best; see the research notes).
- **Size.** A small recurrent network or transformer, some hundreds of thousands to two million numbers. A forward pass per sixteenth in numpy is a few milliseconds (*expected*); the look-ahead buffer covers it.
- **Training, and this is the part that makes it smart.**
  1. Teach it under the conditions it will meet. The true chord chart is fed through a simulation of the detector (the measured lag, the measured confusions, the blips), and the model's notes are scored against what the soloist played over the **true** chords. Recent work is clear that plain next-step training fails when the future is hidden.
  2. Train on its own output as well as on perfect history, so that it does not fall into repeating itself.
  3. Later, reward-based tuning: reward for fitting the true harmony at each step and for agreeing with a teacher model that was allowed to see ahead (the ReaLchords recipe).
- **Data.** GuitarSet solos (in use). The owner's captures: every bar kept with Enter is a bar the owner liked, which is a label nobody else has. The owner's own MIDI. Public-domain scores (PDMX, the subset without licence conflicts) for general melodic and bass sense; whether it carries chord symbols has not been checked.
- **The contract stays outside the model.** Scale, range and one note at a time are enforced on its output as they are today.
- **Training needs a real framework.** The hand-written numpy trainers do not extend to models with memory. PyTorch or MLX as a development-only dependency, weights exported to `.npz`; the run time stays numpy.

## 4. Scheduler: commit late

**Job.** Sit between the players and the MIDI port.

- Players write notes into a buffer a few sixteenths ahead of the clock.
- A note is **committed** one tick before it sounds. Until then it can be replaced: if the forecast for beat one changes with two sixteenths to go, the bass note changes with it.
- A player that takes longer than a tick (a model) is asked earlier; a late answer still has notes waiting (the StreamMUSE arrangement).
- The MIDI contract (one note per voice, every note-on gets its note-off, all released on stop) is enforced here and nowhere else.

In a plugin the audio thread only copies audio in and sends committed notes out; listening and playing run on a worker thread. That is why a library that is safe on the audio thread is not required, and why timings must be taken inside a loaded Live set and not alone.

## 5. Memory and the bench

**Session log.** Per sixteenth: what was heard (the forecast and its source), what each voice played, the player's energy and onsets, and what was captured. Small, local, and the raw material for three things: capture (as now), the owner's training data, and replay.

**The bench is part of the architecture, not a tool beside it.** `tools/bench_jam.py` and `tools/bench_loop.py` replay recorded guitar through the whole chain and score the notes against the truth. Every part above has a number it must move:

| Part | Number | Today |
|---|---|---|
| Harmony model | bass on beat one is the root, third round of a repeated progression | 53% with form memory, a different player each round (rock 79%, singer-songwriter 82%); 17% following |
| Harmony model + players | bass on beat one is any chord tone, first time through | 55% with form memory (48% following) |
| Listener | chord right on unseen progressions; minor against major; median reaction | 54–69%; 48% against 73%; 0.34 s |
| Players | lead chord tones on the beat; lead notes outside the true scale; avoid notes | 61%; 6%; 9.4% |
| Learned player | the owner's choice in a blind test, with the numbers above no worse | not judged |

## What stays as it is

- The generator interface (`step(Context)`, `reset()`), the direction of dependencies, numpy at run time.
- Tempo and bar position from the session, never inferred.
- Link Audio from the guitar track as the standard source: the guitar alone, none of our own notes. Own-note masking and the tap remain for those without Live 12.4.
- MIDI out only; local only.

## What changes, module by module

| Now | Becomes |
|---|---|
| `chords.py`: features, classifier, belief, key, feel and own notes in `ChordDetector` | `chords.py` keeps features, classifier and own notes and emits evidence; belief and key move to `harmony.py` |
| `loop.py`: `ProgressionTracker`, exact loops up to 8 bars | `harmony.py`: form memory, prior, belief, the `Harmony` interface |
| `melody.py`: `Context(chord, key, next_chord, …)` | the same plus `harmony`; rules gain hedging |
| `engine.py`: decides and sends on the sixteenth | asks players ahead, commits late, logs the session |
| `learned.py`: one hidden layer, half a bar of memory | a step model with bars of memory, trained under detector conditions |
| `tools/train_*.py`: numpy by hand | a framework for training; numpy weights out |

## Order and risk

The order is in [ROADMAP.md](../ROADMAP.md). The first two parts to build are the harmony model and the hedging rules, because they need no new data and no new model, and the bench says they hold most of the gain. The risks, plainly:

- **A repeat on the bench is not a person repeating.** With the same take tiled, rounds agree far more than a person's would (57% against 27%). Use `--rotate`, which gives each round to a different player, and treat a real session through Live as the test that counts.
- **A confident wrong forecast is worse than none.** The numbers to watch are wrong notes against the truth with prediction on, and how fast it lets go when the player leaves the form.
- **A learned player may not beat the rules.** The blind test exists to find out before more is built.
- **Licences.** Every dataset named here is marked with what was read. Until "sell or personal" is decided, only CC BY, CC0, MIT and the owner's own material go into anything shipped.
