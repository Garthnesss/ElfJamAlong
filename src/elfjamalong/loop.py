"""Know what comes next: remember the form of the session and expect its chords.

The detector reports a chord a moment after it is played, so the first notes of a
bar are otherwise chosen over the previous chord. This keeps the session as a row of
half-bar slots, each holding the chord heard there (read a little late, to allow for
the detector's lag). At the start of every slot it looks for earlier places where the
recent slots looked like the last few now, at any distance up to 32 bars, and lets
them vote on what comes next. A loop is the simplest case; a 12-bar blues, a verse
that comes back, or a round with one chord misheard or changed work the same way,
because a match may differ by a bar here and there and every earlier round gets a vote.

While it expects a chord, it answers with that chord as the slot begins, before the
detector has caught up. The moment what is heard is neither the expected chord nor
the chord that was sounding as the slot began, it answers with what is heard; after a
short run of that it stops expecting until the next slot.
"""

from __future__ import annotations

from collections import Counter
from typing import Callable

from .theory import Chord

STEPS_PER_BAR = 16
SLOT = 8  # sixteenths per slot: half a bar
MAX_BARS = 32  # furthest back a match is looked for
MAX_LAG = 5  # sixteenths


class ProgressionTracker:
    def __init__(self, tempo: Callable[[], float] = lambda: 120.0, lag_s: float = 0.3, break_s: float = 0.35,
                 min_matched: int = 4):
        self._tempo, self.lag_s, self.break_s, self.min_matched = tempo, lag_s, break_s, min_matched
        self.reset()

    def reset(self) -> None:
        self._heard: dict[int, Chord] = {}
        self._tokens: dict[int, Chord] = {}  # final slot tokens
        self._changes: list[int] = []  # steps where the heard chord changed
        self._first: int | None = None
        self._last: int | None = None
        self._slot: int | None = None
        self._expect: Chord | None = None
        self._next: Chord | None = None
        self._misses = 0
        self.loop_steps: int | None = None  # distance of the strongest match, if any
        self.expected = False  # whether the last answer came from what the form memory expects

    @property
    def expecting(self) -> Chord | None:
        """The chord the form memory expects in the current half bar (None: nothing expected)."""
        return self._expect

    # ----------------------------------------------------------------- memory

    def _steps(self, seconds: float) -> int:
        return round(seconds * self._tempo() / 60 * 4)

    def _lag(self) -> int:
        """The detector's delay in sixteenths: where changes land within a slot (chords change on slot lines)."""
        seen = sorted(s % SLOT for s in self._changes[-16:] if s % SLOT <= MAX_LAG)
        lag = seen[(len(seen) - 1) // 2] if len(seen) >= 3 else self._steps(self.lag_s)
        return max(0, min(MAX_LAG, lag))

    def _token(self, q: int, lag: int, now: int) -> Chord | None:
        """The chord heard most in slot q (read `lag` late); a tie goes to the later chord."""
        if q in self._tokens:
            return self._tokens[q]
        start, end = q * SLOT + lag, q * SLOT + SLOT + lag
        if self._first is None or start < self._first:
            return None
        counts: Counter = Counter()
        latest: dict[Chord, int] = {}
        for s in range(start, min(end, now + 1)):
            c = self._heard.get(s)
            if c is not None:
                counts[c] += 1
                latest[c] = s
        if not counts:
            return None
        token = max(counts, key=lambda c: (counts[c], latest[c]))
        if end <= now + 1:
            self._tokens[q] = token
        return token

    def _vote(self, q: int, step: int) -> None:
        """At the first step of slot q: what do earlier matches say slots q and the next bar's first hold?"""
        lag = self._lag()
        self._tokens = {k: v for k, v in self._tokens.items() if k >= q - 2 * MAX_BARS * 2 - 4}
        tok = {a: self._token(a, lag, step) for a in range(q - 1, q - 1 - 2 * MAX_BARS * 2 - 1, -1)}
        tok = {a: t for a, t in tok.items() if t is not None}
        next_bar = (q // 2 + 1) * 2
        weights: Counter = Counter()
        next_weights: Counter = Counter()
        voters: dict[Chord, list[tuple[int, int]]] = {}
        for d in range(2, 2 * MAX_BARS + 1, 2):  # whole bars only
            # A bar that differs (misheard, or played differently this time) does not end a match.
            matched = changes = misses = in_a_row = 0
            previous = None
            a = q - 1
            while a - d in tok and a in tok:
                if tok[a] == tok[a - d]:
                    matched += 1
                    in_a_row = 0
                    if previous is not None and previous != tok[a]:
                        changes += 1
                    previous = tok[a]
                else:
                    misses += 1
                    in_a_row += 1
                    previous = None
                    if in_a_row > 2 or misses > 2 + matched // 8:  # a bar may differ; more than that ends it
                        break
                a -= 1
            if matched < self.min_matched or changes < 1 or q - d not in tok:
                continue
            w = min(changes, 8)
            weights[tok[q - d]] += w
            voters.setdefault(tok[q - d], []).append((w, d))
            if next_bar - d in tok and next_bar - d < q:
                next_weights[tok[next_bar - d]] += w
        self._expect = self._next = None
        self.loop_steps = None
        if weights:
            best, w = weights.most_common(1)[0]
            if w > sum(weights.values()) / 2:
                self._expect = best
                top = max(x for x, _ in voters[best])
                self.loop_steps = SLOT * min(d for x, d in voters[best] if x == top)
                if next_weights:
                    nb, nw = next_weights.most_common(1)[0]
                    if nw > sum(next_weights.values()) / 2:
                        self._next = nb

    # ----------------------------------------------------------------- update

    def update(self, step: int, heard: Chord) -> tuple[Chord, Chord | None]:
        """Record the chord heard at `step`. Returns (chord to play over now, chord of the next bar or None)."""
        if self._last is not None and not (0 < step - self._last <= 4):
            self.reset()  # the clock jumped
        if self._first is None:
            self._first = step
        if self._last is not None:
            for s in range(self._last + 1, step):  # steps nobody asked about: what was heard before
                self._heard[s] = self._heard[self._last]
            if heard != self._heard[self._last]:
                self._changes.append(step)
                self._changes = self._changes[-32:]
        self._heard[step] = heard
        before = self._heard.get(self._last) if self._last is not None else heard
        self._last = step
        horizon = step - (2 * MAX_BARS + 2) * STEPS_PER_BAR
        if len(self._heard) > (2 * MAX_BARS + 4) * STEPS_PER_BAR:
            self._heard = {s: c for s, c in self._heard.items() if s >= horizon}

        q = step // SLOT
        if q != self._slot:
            self._slot = q
            self._misses = 0
            self._at_start = self._heard.get(q * SLOT - 1, before)  # what was sounding as the slot began
            self._vote(q, step)
        self.expected = False
        if self._expect is None:
            return heard, None
        age = step - q * SLOT
        if heard == self._expect or (heard == self._at_start and age <= self._lag() + 2):
            self._misses = 0 if heard == self._expect else self._misses
            self.expected = True
            return self._expect, self._next
        self._misses += 1
        if self._misses >= max(3, self._steps(self.break_s)):
            self._expect = self._next = None  # not this form, or the player left it: follow until the next slot
            self.loop_steps = None
        return heard, None
