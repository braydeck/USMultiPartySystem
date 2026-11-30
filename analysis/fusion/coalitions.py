"""
Fusion coalition formation for one plurality race: which parties share a ballot line, and whose
nominee heads it. Pure functions over a `Race`, so the rule can be tested on small synthetic races
(analysis/fusion/test_coalitions.py) as well as run on the survey ballots (fusion_plurality.py).

Two steps, then a nominee per line.

  1. Coalitions by closeness. Parties that are each other's closest in factor space start on one
     line (natural partners); every other party starts on its own. Without this, two partners that
     each clear the bar alone never merge, and in states where both are large they split one side's
     vote while the other side consolidates. Then, while some line holds less than
     V% of the race's first preferences, the two closest lines merge, among pairs where at least one
     is under the bar; it stops at two lines. Closeness between two parties is factor-space overlap
     averaged in both directions (the share of A's voters inside B's factor space, and of B's inside
     A's); between two lines it is the mean over their party pairs. A small party is never shut out:
     it merges into the line closest to it, so raising V means fewer, larger coalitions.

  2. Followability check, from the ballots. When fewer than F% of an endorsing party's voters
     would vote for its own line's nominee, the party moves to the line whose nominee most of them
     would vote for, if that is a different line. A party left alone under the bar after its
     partners move joins the line its voters prefer. Shares come from each voter's ranking over the
     nominees actually on the ballot. One move per round, weakest follower first; rounds stop when
     nothing moves, capped at MAX_ROUNDS (the caller reports races that do not settle). F = 0 turns
     the check off, leaving closeness alone to decide.

  Nominee: the line's member with the most first preferences (size rule), or the member highest in
  the race's ranked-pairs order over all voters among members with at least half the first
  preferences of the line's largest party (electability rule). Without that condition a 2% party
  ranked high head-to-head led lines carrying parties ten times its size, and races cycled.

Every party with voters in the race ends on exactly one line. `violations` checks the result
independently of `form`'s bookkeeping.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

MAX_ROUNDS = 50
SENIOR = 0.5  # a most-electable nominee's party has at least this share of the line's largest party's votes


@dataclass(frozen=True)
class Rules:
    rule: str   # "size" | "electability"
    V: float    # % of first preferences a line needs before it stops merging
    F: float    # an endorser moves when fewer than F% of its voters follow its nominee; 0 = no check


@dataclass
class Race:
    """One race, reduced to what formation reads.
    fp[p]      % of votes with p as first choice
    order      parties strongest first under the rule (ranked-pairs order or first preferences)
    closeness  P x P symmetric factor-space overlap, %
    split_fn   nominee bitmask -> P x P matrix, [first choice, vote] as % of each first-choice
               party's voters (memoised here)"""
    fp: np.ndarray
    order: list[int]
    closeness: np.ndarray
    split_fn: object
    _memo: dict = field(default_factory=dict)

    def __post_init__(self):
        self.P = len(self.fp)
        self.pos = {p: i for i, p in enumerate(self.order)}
        self.present = [p for p in range(self.P) if self.fp[p] > 0]

    def split(self, mask: int) -> np.ndarray:
        if mask not in self._memo:
            self._memo[mask] = self.split_fn(mask)
        return self._memo[mask]


def mask_of(parties) -> int:
    m = 0
    for p in parties:
        m |= 1 << p
    return m


def share(race: Race, L) -> float:
    return float(sum(race.fp[p] for p in L))


def line_closeness(race: Race, a, b) -> float:
    return float(race.closeness[np.ix_(sorted(a), sorted(b))].mean())


def build(race: Race, V: float) -> list[frozenset]:
    """Step 1: natural partners together, then merge the closest lines until every line holds V% or
    two lines remain."""
    pres = race.present
    best = {a: max((b for b in pres if b != a), key=lambda b: (race.closeness[a, b], -race.pos[b])) for a in pres}
    lines, done = [], set()
    for a in pres:
        if a in done:
            continue
        L = frozenset([a, best[a]]) if best.get(best[a]) == a else frozenset([a])
        lines.append(L)
        done |= L
    while len(lines) > 2 and min(share(race, L) for L in lines) < V - 1e-9:
        best = None
        for i in range(len(lines)):
            for j in range(i + 1, len(lines)):
                if share(race, lines[i]) >= V - 1e-9 and share(race, lines[j]) >= V - 1e-9:
                    continue
                key = (line_closeness(race, lines[i], lines[j]), -share(race, lines[i] | lines[j]),
                       -min(race.pos[p] for p in lines[i] | lines[j]))
                if best is None or key > best[0]:
                    best = (key, i, j)
        _, i, j = best
        lines = [L for k, L in enumerate(lines) if k not in (i, j)] + [lines[i] | lines[j]]
    return lines


def nominee(race: Race, r: Rules, L) -> int:
    largest = max(L, key=lambda p: (race.fp[p], -race.pos[p]))
    if r.rule == "size":
        return largest
    senior = [p for p in L if race.fp[p] >= SENIOR * race.fp[largest] - 1e-9]
    return min(senior, key=lambda p: race.pos[p])


def form(race: Race, r: Rules, max_rounds: int = MAX_ROUNDS):
    """Returns ({nominee: [nominee, endorsers...]}, settled, rounds)."""
    lines = build(race, r.V)
    settled, rnd = True, 0
    if r.F > 0:
        settled = False
        for rnd in range(1, max_rounds + 1):
            noms = [nominee(race, r, L) for L in lines]
            M = race.split(mask_of(noms))
            move = None  # (follow share, strength position, party, from line, to line)
            for i, (L, n) in enumerate(zip(lines, noms)):
                for p in L - {n}:
                    if M[p, n] >= r.F - 1e-9:
                        continue
                    s, j = max((M[p, m], j) for j, m in enumerate(noms))
                    if s > M[p, n] + 1e-9 and (move is None or (M[p, n], race.pos[p]) < move[:2]):
                        move = (M[p, n], race.pos[p], p, i, j)
            if move is None and len(lines) > 2:  # a party stranded alone under the bar
                for i, L in enumerate(lines):
                    p = next(iter(L))
                    if len(L) == 1 and race.fp[p] < r.V - 1e-9:
                        Mo = race.split(mask_of(noms) & ~(1 << p))  # p's voters with p standing down
                        _, j = max((Mo[p, m], j) for j, m in enumerate(noms) if j != i)
                        move = (0.0, race.pos[p], p, i, j)
                        break
            if move is None:
                settled = True
                break
            _, _, p, i, j = move
            new = [L - {p} if k == i else L for k, L in enumerate(lines)]
            new[j] = new[j] | {p}
            lines = [L for L in new if L]
    noms = [nominee(race, r, L) for L in lines]
    out = {n: [n] + sorted((m for m in L if m != n), key=lambda q: race.pos[q]) for L, n in zip(lines, noms)}
    return out, settled, rnd


def violations(race: Race, r: Rules, lines: dict[int, list[int]]) -> list[str]:
    """What a set of lines gets wrong; empty when it holds. Independent of `form`'s bookkeeping."""
    bad = []
    seen = [p for ms in lines.values() for p in ms]
    if sorted(seen) != sorted(race.present):
        bad.append("lines do not partition the parties with voters in the race")
    for X, ms in lines.items():
        if ms[0] != X:
            bad.append(f"line {X}: nominee not listed first")
        if nominee(race, r, ms) != X:
            bad.append(f"line {X}: nominee is not the line's {r.rule} pick")
    if r.F > 0:
        M = race.split(mask_of(lines))
        for X, ms in lines.items():
            if ms == [X] and len(lines) > 2 and race.fp[X] < r.V - 1e-9:
                bad.append(f"{X} runs alone under the bar")
            for m in ms[1:]:
                best = max(M[m, n] for n in lines)
                if M[m, X] < r.F - 1e-9 and best > M[m, X] + 1e-9:
                    bad.append(f"followability: {M[m, X]:.1f}% of {m}'s voters vote {X} < {r.F}, "
                               f"and {best:.1f}% follow another line")
    return bad
