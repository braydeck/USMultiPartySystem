"""
Fusion coalition formation for one plurality race: which parties share a ballot line, whose nominee
heads it, and how its voters vote. Pure functions over a `Race`, so the rule can be tested on small
synthetic races (analysis/fusion/test_coalitions.py) as well as run on the survey ballots
(fusion_plurality.py).

Lines form in three steps:

  1. Natural partners. Parties that are each other's closest in factor space start on one line.
     Closeness is factor-space overlap in the race: the share of A's voters inside B's 90% shape and
     of B's inside A's, averaged, with state rows shrunk toward the national figure. Between lines it
     is the mean over their party pairs.

  Then, repeated until nothing changes (capped at MAX_ROUNDS; the caller reports races that do not
  settle):

  2. Ballot check. An endorsing party fewer than half of whose voters vote for its line's nominee
     moves to the line whose nominee more of them vote for. One move per round, weakest follower
     first.

  3. The smallest line joins the line closest to it, while no line has a majority of the vote and
     more than two lines remain. Among lines, it takes the closest one whose merged nominee at least
     half of each of its parties' voters would vote for; if none qualifies, the line whose nominee
     most of its voters vote for, so the ballot check does not undo the merger. Once a line has a majority, no merger can change the winner, so
     merging stops there: coalitions form until someone wins, smallest parties first.

  Rules tried and dropped: merging the closest pair of lines anywhere put the center with the right
  nationally on a near-tie in overlap; letting only the lines behind the leader merge, or merging
  the smallest set of them that beats the leader, put Progressive on the Nationalist line in New York;
  the closest-member distance between lines chained into one line holding nearly every party.

Nominee: the line's largest party (size rule), or the member highest in the race's head-to-head
(ranked-pairs) order over all voters, among members with at least half the first preferences of the
line's largest party (electability rule).

Voting is plurality. A voter whose favorite party has a nominee votes for it. Everyone else votes,
under the `rank` model, for the nominee they rank highest; under the `split` model, their vote is
split across the nominees in proportion to their membership probabilities (falling back to rank when
those are all zero). With endorsement pull > 0, that share of an endorsing party's voters who would
not vote for its nominee do so anyway (a party cue). Pull is an assumption, not measured.

`violations` checks a result independently of `form`'s bookkeeping.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations

import numpy as np

MAX_ROUNDS = 50
FOLLOW = 50.0  # ballot check: % of an endorser's voters who must vote for its nominee
SENIOR = 0.5   # a most-electable nominee's party has at least this share of the line's largest party's votes


@dataclass(frozen=True)
class Rules:
    rule: str     # "size" | "electability"
    model: str    # "rank" | "split"
    pull: float   # 0..1, share of non-following endorser voters who follow the endorsement anyway


class Voters:
    """Weight-free voter data for one race, shared by the full sample and every resample.
    `shares(mask, model)` is each voter's vote over the nominees in `mask` (N x P, rows sum to 1)."""

    def __init__(self, rank: np.ndarray, prob: np.ndarray):
        self.rank, self.prob = rank, prob
        self.N, self.P = rank.shape
        self.first = np.argmin(rank, axis=1)
        self.F = np.zeros((self.N, self.P), dtype=np.float32)
        self.F[np.arange(self.N), self.first] = 1
        self._cache: dict = {}

    def shares(self, mask: int, model: str) -> np.ndarray:
        key = (mask, model)
        if key not in self._cache:
            cand = [p for p in range(self.P) if mask >> p & 1]
            vote = np.asarray(cand)[np.argmin(self.rank[:, cand], axis=1)]
            S = np.zeros((self.N, self.P), dtype=np.float32)
            S[np.arange(self.N), vote] = 1
            if model == "split":
                rows = np.flatnonzero(~np.isin(self.first, cand))
                pr = self.prob[np.ix_(rows, cand)]
                tot = pr.sum(axis=1)
                ok = tot > 1e-12
                rows, pr, tot = rows[ok], pr[ok], tot[ok]
                S[rows] = 0
                S[np.ix_(rows, cand)] = pr / tot[:, None]
            self._cache[key] = S
        return self._cache[key]


@dataclass
class Race:
    voters: Voters
    w: np.ndarray
    closeness: np.ndarray  # P x P symmetric factor overlap in this race, %
    order: list | None = None  # parties strongest first head-to-head over all voters (electability rule)
    _memo: dict = field(default_factory=dict)

    def __post_init__(self):
        P = self.voters.P
        fp = np.bincount(self.voters.first, weights=self.w, minlength=P)
        self.total = fp.sum()
        self.fp = fp / self.total * 100
        self.present = [p for p in range(P) if fp[p] > 0]
        self.pos = {p: i for i, p in enumerate(sorted(self.present, key=lambda p: (-self.fp[p], p)))}
        self.hpos = {p: i for i, p in enumerate(self.order)} if self.order is not None else self.pos
        self._denom = np.where(fp > 0, fp, 1.0)

    def split(self, mask: int, model: str) -> np.ndarray:
        """[first choice, vote] as % of each first-choice party's voters."""
        key = (mask, model)
        if key not in self._memo:
            S = self.voters.shares(mask, model)
            M = self.voters.F.T @ (S * self.w[:, None].astype(np.float32))
            self._memo[key] = M.astype(float) / self._denom[:, None] * 100
        return self._memo[key]


def mask_of(parties) -> int:
    m = 0
    for p in parties:
        m |= 1 << p
    return m


def as_dict(lines, noms) -> dict[int, list[int]]:
    return {n: [n] + sorted(m for m in L if m != n) for L, n in zip(lines, noms)}


def matrix(race: Race, r: Rules, lines: dict[int, list[int]]) -> np.ndarray:
    """Vote matrix on this ballot, with endorsement pull applied to endorsing parties' voters."""
    M = race.split(mask_of(lines), r.model)
    if r.pull <= 0:
        return M
    M = M.copy()
    for X, ms in lines.items():
        for m in ms[1:]:
            M[m] *= 1 - r.pull
            M[m, X] += r.pull * 100
    return M


def totals(race: Race, r: Rules, lines: dict[int, list[int]]) -> dict[int, float]:
    """% of the race's votes per nominee."""
    M = matrix(race, r, lines)
    return {X: float(race.fp @ M[:, X] / 100) for X in lines}


def largest(race: Race, L) -> int:
    return min(L, key=lambda p: race.pos[p])


def line_closeness(race: Race, a, b) -> float:
    """Mean closeness over the two lines' party pairs."""
    return float(race.closeness[np.ix_(sorted(a), sorted(b))].mean())


def nominee(race: Race, r: Rules, L) -> int:
    """Largest party (size), or the member highest in the race's head-to-head order among members
    with at least half the first preferences of the line's largest party (electability)."""
    big = largest(race, L)
    if r.rule == "size":
        return big
    return min((p for p in L if race.fp[p] >= SENIOR * race.fp[big] - 1e-9), key=lambda p: race.hpos[p])


def nominees(race: Race, r: Rules, lines: list, noms: list | None = None) -> list[int]:
    return [nominee(race, r, L) for L in lines]


def ballot_move(race: Race, r: Rules, lines: list, noms: list):
    """The weakest follower below FOLLOW with a line its voters prefer: (party, from, to) or None."""
    M = matrix(race, r, as_dict(lines, noms))
    move = None
    for i, (L, n) in enumerate(zip(lines, noms)):
        for p in L - {n}:
            if M[p, n] >= FOLLOW - 1e-9:
                continue
            s, j = max((M[p, m], j) for j, m in enumerate(noms))
            if s > M[p, n] + 1e-9 and (move is None or (M[p, n], race.pos[p]) < move[0]):
                move = ((M[p, n], race.pos[p]), p, i, j)
    return None if move is None else move[1:]


def has_majority(race: Race, r: Rules, lines: list, noms: list) -> bool:
    return len(lines) <= 2 or max(totals(race, r, as_dict(lines, noms)).values()) > 50 + 1e-9


def natural_partners(race: Race) -> list[frozenset]:
    pres = race.present
    best = {a: max((b for b in pres if b != a), key=lambda b: (race.closeness[a, b], -race.pos[b]), default=None)
            for a in pres}
    lines, done = [], set()
    for a in sorted(pres, key=lambda p: race.pos[p]):
        if a in done:
            continue
        b = best[a]
        L = frozenset([a, b]) if b is not None and b not in done and best.get(b) == a else frozenset([a])
        lines.append(L)
        done |= L
    return lines


def share(race: Race, L) -> float:
    return float(sum(race.fp[p] for p in L))


def smallest_join(race: Race, r: Rules, lines: list, noms: list) -> tuple[int, int, int]:
    """The smallest line, the line it joins, and the merged line's nominee. It joins the closest line
    whose merged nominee at least half of each of its parties' voters would vote for; if none
    qualifies, the line whose nominee most of its voters vote for (so the ballot check does not
    undo the merger)."""
    i = min(range(len(lines)), key=lambda k: (share(race, lines[k]), -min(race.pos[p] for p in lines[k])))
    others = [k for k in range(len(lines)) if k != i]
    M = matrix(race, r, as_dict(lines, noms))
    followed, best = [], None
    for k in others:
        merged = lines[i] | lines[k]
        X = nominee(race, r, merged)
        trial = [L for j, L in enumerate(lines) if j not in (i, k)] + [merged]
        tn = [n for j, n in enumerate(noms) if j not in (i, k)] + [X]
        Mt = matrix(race, r, as_dict(trial, tn))
        if all(Mt[p, X] >= FOLLOW - 1e-9 for p in merged if p != X):
            followed.append(k)
    if followed:
        k = max(followed, key=lambda k: (line_closeness(race, lines[i], lines[k]), -share(race, lines[k])))
    else:
        vote = {k: sum(race.fp[p] * M[p, noms[k]] for p in lines[i]) for k in others}
        k = max(others, key=lambda k: (vote[k], line_closeness(race, lines[i], lines[k])))
    return i, k, nominee(race, r, lines[i] | lines[k])


def form(race: Race, r: Rules, max_rounds: int = MAX_ROUNDS):
    """Returns ({nominee: [nominee, endorsers...]}, settled, rounds)."""
    lines = natural_partners(race)
    noms = nominees(race, r, lines)
    settled, rnd = False, 0
    for rnd in range(1, max_rounds + 1):
        mv = ballot_move(race, r, lines, noms)
        if mv is not None:
            p, i, j = mv
            new = [L - {p} if k == i else (L | {p} if k == j else L) for k, L in enumerate(lines)]
            keep = [k for k, L in enumerate(new) if L]
            lines = [new[k] for k in keep]
            noms = nominees(race, r, lines, [noms[k] if noms[k] in new[k] else largest(race, new[k]) for k in keep])
            continue
        if not has_majority(race, r, lines, noms):
            i, j, _ = smallest_join(race, r, lines, noms)
            merged = lines[i] | lines[j]
            rest = [k for k in range(len(lines)) if k not in (i, j)]
            lines = [lines[k] for k in rest] + [merged]
            noms = nominees(race, r, lines, [noms[k] for k in rest] + [largest(race, merged)])
            continue
        settled = True
        break
    return as_dict(lines, noms), settled, rnd


def violations(race: Race, r: Rules, lines: dict[int, list[int]]) -> list[str]:
    """What a set of lines gets wrong; empty when it holds. Recomputes each condition directly."""
    bad = []
    seen = [p for ms in lines.values() for p in ms]
    if sorted(seen) != sorted(race.present):
        bad.append("lines do not partition the parties with voters in the race")
        return bad
    for i, (X, ms) in enumerate(lines.items()):
        if ms[0] != X:
            bad.append(f"line {X}: nominee not listed first")
        if X != nominee(race, r, ms):
            bad.append(f"line {X}: nominee is not the line's {r.rule} pick")
    M = matrix(race, r, lines)
    for X, ms in lines.items():
        for m in ms[1:]:
            if M[m, X] < FOLLOW - 1e-9 and max(M[m, n] for n in lines) > M[m, X] + 1e-9:
                bad.append(f"ballot check: {M[m, X]:.1f}% of {m}'s voters vote {X}, and more vote for another line")
    if len(lines) > 2 and max(totals(race, r, lines).values()) <= 50 + 1e-9:
        bad.append("more than two lines and no majority: the smallest line should have joined another")
    return bad
