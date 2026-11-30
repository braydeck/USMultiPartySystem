"""
Fusion coalition formation for one plurality race: which parties share a ballot line, and whose
nominee heads it. Pure functions over a `Race`, so the gates can be tested on small synthetic races
(analysis/fusion/test_coalitions.py) as well as run on the survey ballots (fusion_plurality.py).

Three gates. Shares are % of the race's votes.
  Viability       a party with less than V% of first preferences runs no nominee of its own. It
                  endorses an ally whose line passes the other gates, or it stays off the ballot and
                  its voters choose among the candidates who are on it. The two largest parties in a
                  race can always field a nominee, so every race has a contest.
  Senior partner  a line with endorsers takes its nominee from a party with at least S x the first
                  preferences of the largest party on the line.
  Followability   each endorsing party has at least F% of its own voters (first choice = that party)
                  voting for the nominee on a ballot of that nominee against every party off the
                  line that can field a nominee: the share of the endorser's vote that carries over.
A line with endorsers must leave at least one rival off it: with no rival, every endorser's
carry-over is trivially 100%.

Two choices in the followability ballot, each tried the other way first:
  - The nominee is judged against the parties off the line, not the other lines as they stand.
    Against the standing lines, a race down to two lines makes every further merge look followed
    (no rival left), and four states snowballed into one line holding every party.
  - Carry-over is the share voting for the nominee, not the share ranking it above the strongest
    rival only. Against one rival, Progressive endorsed Conservative whenever Nationalist was the
    strongest rival, and most races cycled without settling.

Optional extra filter, off by default: each endorser must also clear a closeness bar to the nominee
(`extra`, factor-space overlap or bloc agreement on the Legislation bills, at `tau`).

Formation iterates to a stable state. Each round, in the rule's strength order, every party that is
not heading a line with endorsers picks, among the lines it could join (or the line it is already
in) whose gates would pass, the one whose nominee most of its voters would vote for; heading the
line itself counts as best; ties go to the larger line, then to staying put. With no such line it
runs alone, or stays off the ballot if it is below viability. Each changed line then re-picks its
nominee among its eligible members (most first preferences under the size rule, highest in the
race's ranked-pairs order under the electability rule), and a line with no eligible nominee breaks
up. Rounds stop when a whole round changes nothing, capped at MAX_ROUNDS; unsettled races are
reported by the caller. `form` returns only the lines on the ballot; a party on none of them is off
the ballot. Every returned line satisfies all three gates by construction (`violations` checks it
independently).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

MAX_ROUNDS = 50


@dataclass(frozen=True)
class Gates:
    rule: str                        # "size" | "electability"
    V: float                         # viability, % of first preferences
    S: float                         # senior partner ratio
    F: float                         # followability, % of the endorser's voters
    extra: np.ndarray | None = None  # P x P closeness (%), endorser row, nominee column
    tau: float = 0.0                 # bar for `extra`


@dataclass
class Race:
    """One race's voters, reduced to what the gates read.
    fp[p]     % of votes with p as first choice
    order     parties strongest first under the rule (ranked-pairs order or first preferences)
    split_fn  nominee bitmask -> P x P matrix, [first choice, vote] as % of each first-choice
              party's voters (memoised here)"""
    fp: np.ndarray
    order: list[int]
    split_fn: object
    _memo: dict = field(default_factory=dict)

    def __post_init__(self):
        self.P = len(self.fp)
        self.pos = {p: i for i, p in enumerate(self.order)}
        self.top2 = frozenset(int(p) for p in np.argsort(-self.fp, kind="stable")[:2])

    def split(self, mask: int) -> np.ndarray:
        if mask not in self._memo:
            self._memo[mask] = self.split_fn(mask)
        return self._memo[mask]


def mask_of(parties) -> int:
    m = 0
    for p in parties:
        m |= 1 << p
    return m


def can_nominate(race: Race, g: Gates, p: int) -> bool:
    """Viability: p may field a nominee (its own line, or heading a shared one)."""
    return race.fp[p] >= g.V - 1e-9 or p in race.top2


def rivals(race: Race, g: Gates, members) -> list[int]:
    """Parties off the line that can field a nominee."""
    return [q for q in range(race.P) if q not in members and can_nominate(race, g, q)]


def ballot(race: Race, g: Gates, X: int, members) -> list[int]:
    """X against every party off the line that can field a nominee, each running its own."""
    return [X] + rivals(race, g, members)


def follow_share(race: Race, g: Gates, m: int, X: int, members) -> float:
    """% of m's voters who vote for X when X heads a line of `members`."""
    return float(race.split(mask_of(ballot(race, g, X, members)))[m, X])


def endorses(race: Race, g: Gates, m: int, X: int, members) -> bool:
    if follow_share(race, g, m, X, members) < g.F - 1e-9:
        return False
    if g.extra is not None and g.extra[m, X] < g.tau - 1e-9:
        return False
    return True


def eligible(race: Race, g: Gates, X: int, members: frozenset) -> bool:
    """Can X head a line of `members`?"""
    if not can_nominate(race, g, X):
        return False
    if len(members) == 1:
        return True
    if not rivals(race, g, members):
        return False
    if race.fp[X] < g.S * max(race.fp[m] for m in members) - 1e-9:
        return False
    return all(endorses(race, g, m, X, members) for m in members if m != X)


def pick(race: Race, g: Gates, members: frozenset) -> int | None:
    """The line's nominee under the rule, among members who pass every gate; None if nobody does."""
    cands = [X for X in members if eligible(race, g, X, members)]
    if not cands:
        return None
    if g.rule == "size":
        return max(cands, key=lambda X: (race.fp[X], -race.pos[X]))
    return min(cands, key=lambda X: race.pos[X])


def _settle(race: Race, g: Gates, lines: list[frozenset]) -> tuple[list[frozenset], list[int | None]]:
    """Nominee for every line; a line with no eligible nominee breaks into parties running alone.
    A party alone below viability gets None: it is off the ballot."""
    out_lines, out_noms = [], []
    for L in lines:
        X = pick(race, g, L)
        if X is None:
            for p in sorted(L, key=lambda q: race.pos[q]):
                out_lines.append(frozenset([p]))
                out_noms.append(p if can_nominate(race, g, p) else None)
        else:
            out_lines.append(L)
            out_noms.append(X)
    return out_lines, out_noms


def form(race: Race, g: Gates, max_rounds: int = MAX_ROUNDS):
    """Returns ({nominee: [nominee, endorsers...]}, settled, rounds). Parties on no line are off the ballot."""
    lines, noms = _settle(race, g, [frozenset([p]) for p in race.order])
    settled, rnd = False, 0
    for rnd in range(1, max_rounds + 1):
        before = set(zip(lines, noms))
        for p in race.order:
            cur = next(i for i, L in enumerate(lines) if p in L)
            solo = len(lines[cur]) == 1
            if noms[cur] == p and not solo:
                continue  # a line's head keeps its line; only joining parties choose
            best_key, best = None, None
            for i, L in enumerate(lines):
                if i == cur and solo:
                    continue  # running alone (or staying off) is the fallback, not an option
                members = L if i == cur else L | {p}
                X = pick(race, g, members)
                if X is None:
                    continue
                pref = 101.0 if X == p else follow_share(race, g, p, X, members)
                key = (pref, float(sum(race.fp[m] for m in members)), i == cur, -race.pos[X])
                if best_key is None or key > best_key:
                    best_key, best = key, i
            if best == cur or (best is None and solo):
                continue
            moved = []
            for j, L in enumerate(lines):
                if j == cur:
                    if not solo:
                        moved.append(L - {p})
                elif j == best:
                    moved.append(L | {p})
                else:
                    moved.append(L)
            if best is None:
                moved.append(frozenset([p]))
            lines, noms = _settle(race, g, moved)
        if set(zip(lines, noms)) == before:
            settled = True
            break
    out = {n: [n] + sorted((m for m in L if m != n), key=lambda q: race.pos[q])
           for L, n in zip(lines, noms) if n is not None}
    return out, settled, rnd


def violations(race: Race, g: Gates, lines: dict[int, list[int]]) -> list[str]:
    """Every gate a set of lines breaks; empty when all hold. Independent of `form`'s bookkeeping."""
    bad = []
    seen: list[int] = []
    for X, members in lines.items():
        seen += members
        if members[0] != X:
            bad.append(f"line {X}: nominee not listed first")
        if not can_nominate(race, g, X):
            bad.append(f"viability: {X} has {race.fp[X]:.2f} < {g.V} but fields a nominee")
        if len(members) == 1:
            continue
        ms = frozenset(members)
        if not rivals(race, g, ms):
            bad.append(f"line {X} leaves no rival off it")
        top = max(race.fp[m] for m in members)
        if race.fp[X] < g.S * top - 1e-9:
            bad.append(f"senior partner: {X} has {race.fp[X]:.2f} < {g.S} x {top:.2f}")
        for m in members[1:]:
            f = follow_share(race, g, m, X, ms)
            if f < g.F - 1e-9:
                bad.append(f"followability: {f:.1f}% of {m}'s voters vote {X} < {g.F:.1f}")
            if g.extra is not None and g.extra[m, X] < g.tau - 1e-9:
                bad.append(f"extra filter: {m}->{X} {g.extra[m, X]:.1f} < {g.tau:.1f}")
    if len(seen) != len(set(seen)):
        bad.append("a party is on two lines")
    for q in sorted(set(range(race.P)) - set(seen)):
        if can_nominate(race, g, q):
            bad.append(f"{q} can field a nominee but is on no line")
    return bad
