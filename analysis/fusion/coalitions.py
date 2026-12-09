"""
Fusion coalition formation for one plurality race: which parties share a ballot line, whose nominee
heads it, and how its voters vote. Pure functions over a `Race`, so the rule can be tested on small
synthetic races (analysis/fusion/test_coalitions.py) as well as run on the survey ballots
(fusion_plurality.py).

Every party starts on its own line. Each line has a shape in factor space: the mean and covariance
of its voters' four factor scores, recomputed from all of its voters whenever a party joins, so a
coalition is a new shape. Closeness between two lines is how much their shapes overlap: the
Bhattacharyya coefficient of the two Gaussian shapes, 0 to 100 (100 = identical). It counts the
centers, the spreads and the tilts, so a tightly grouped party overlaps a broad one less than their
centers alone suggest. Then, repeated until nothing changes (capped at MAX_ROUNDS; the caller
reports races that do not settle):

  1. Ballot check. An endorsing party passes when more than half of its voters rank its line's
     nominee above the nominee of the strongest rival line: the line, other than its own, with the
     most votes under the current vote model at that point in formation. Other nominees on the ballot
     do not count, so a candidate who cannot win does not veto an endorsement. A party that fails
     moves to the strongest rival's line if it would pass the check there, with that line's nominee and
     its strongest rival recomputed after the move; otherwise it stays where it is, as a merger the ballot
     check would undo at once does not happen (step 2). One move per round, weakest follower first among
     the parties that can move.

  2. The two lines whose shapes overlap most merge, provided they overlap by at least the floor
     (`Rules.floor`) and the ballot check would not undo the merger at once. Merging stops when no
     pair of lines clears the floor; whatever lines are left run, and a party no line clears the
     floor with runs its own candidate. There is no majority target: under plurality the line with
     the most votes wins.

  Rules tried and dropped: natural partners plus the smallest line joining its closest, with
  closeness the share of voters inside each other's 90% shapes (replaced 2026-12-02: a broad shape
  contains many voters of a tight party that sits far from its center); centers alone, ranked by the
  average move weighted by voters (Libertarian joined Nationalist first) or by the largest single
  move (the center joined the right, blocked from the left by DSA's distance); each party tested
  against the rest of its merged coalition (a broad coalition overlapped Progressive more than Labor
  did, so Progressive left Labor); merging until one line's parties were the favorites of a majority
  of voters (replaced 2026-12-02: a line could stop at 51% of voters' favorites while its nominee won
  37% of the vote, because an endorsement does not move its party's voters); merging until a
  nominee won a majority of the vote (DSA's own candidate kept the center-left under 50%, so the right
  merged into it: eight parties on one line); a ballot check against every nominee on the ballot,
  under which a party left a line when fewer than half its voters would vote for the line's nominee
  and more would vote for another (dropped 2026-12-08: a candidate who cannot win vetoed mergers;
  68% of Labor voters are nearer DSA's lone candidate than Solidarity's, so DSA blocked the
  center-left merger).

Nominee: the member most acceptable to the line's own voters (voters whose favorite party is on the
line), by one of two measures. `acceptable`: average ballot position, each voter's ranking of the
line's parties scored 1 for first down to 0 for last. `fit`: the member whose shape overlaps the
line's shape most. Ties go to the larger party. A party that joins a line can become its nominee if
it is the line's most acceptable member.

Rules tried and dropped for the nominee: the line's largest party (a party the ballot check moved
onto another line became that line's nominee by size); the head-to-head winner over all voters, from
a party at least half the largest's size (replaced by acceptability to the coalition's own voters);
barring a moved party from taking the nomination (a patch, made unnecessary by acceptability).

Voting is plurality, and voters follow their own party's line: each voter votes the line of their
favorite (rank-1) party, which counts for the nominee that line endorses (endorsement pull 1.0, the
default since 2026-12-08). A voter whose party runs its own candidate votes for that candidate. Pull
below 1 is a sensitivity setting: a voter whose favorite party has a nominee still votes for it, and
an endorsing party's voters vote sincerely among the nominees, under the `rank` model for the one
they rank highest, under the `split` model split in proportion to their membership probabilities
(falling back to rank when those are all zero); then that share of them who would not vote for
their line's nominee do so anyway.

`violations` checks a result independently of `form`'s bookkeeping.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations

import numpy as np

MAX_ROUNDS = 50
FOLLOW = 50.0  # ballot check: an endorser passes when more than this % of its voters rank its nominee above the strongest rival's


@dataclass(frozen=True)
class Rules:
    rule: str     # "acceptable" | "fit"
    model: str    # "rank" | "split"
    pull: float   # 0..1, share of non-following endorser voters who follow the endorsement anyway (1 = line-following)
    floor: float = 0.0  # 0..100, least shape overlap two lines need to merge


def party_shapes(Z: np.ndarray, first: np.ndarray, w: np.ndarray, P: int,
                 prior: tuple | None = None, counts: np.ndarray | None = None, k: float = 0.0):
    """Each party's weighted mean (P x D) and covariance (P x D x D) of its voters' factor scores.
    With `prior` (national means, covariances), each party is shrunk toward it by `k` respondents."""
    D = Z.shape[1]
    mean, cov = np.zeros((P, D)), np.tile(np.eye(D), (P, 1, 1))
    for a in range(P):
        m = first == a
        W = w[m].sum()
        if W > 0:
            mean[a] = w[m] @ Z[m] / W
            d = Z[m] - mean[a]
            cov[a] = (d * w[m][:, None]).T @ d / W
        if prior is not None:
            n = counts[a]
            mean[a] = (n * mean[a] + k * prior[0][a]) / (n + k)
            cov[a] = (n * cov[a] + k * prior[1][a]) / (n + k)
    return mean, cov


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
    shapes: tuple  # (P x D means, P x D x D covariances) of each party's voters in this race
    _memo: dict = field(default_factory=dict)

    def __post_init__(self):
        P = self.voters.P
        fp = np.bincount(self.voters.first, weights=self.w, minlength=P)
        self.total = fp.sum()
        self.fp = fp / self.total * 100
        self.present = [p for p in range(P) if fp[p] > 0]
        self.pos = {p: i for i, p in enumerate(sorted(self.present, key=lambda p: (-self.fp[p], p)))}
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


def line_shape(race: Race, L) -> tuple[np.ndarray, np.ndarray]:
    """Mean and covariance of all of a line's voters, pooled from its parties' shapes."""
    key = ("shape", frozenset(L))
    if key not in race._memo:
        ps = sorted(L)
        W = race.fp[ps] / race.fp[ps].sum()
        mu, S = race.shapes[0][ps], race.shapes[1][ps]
        m = W @ mu
        second = np.einsum("p,pij->ij", W, S + np.einsum("pi,pj->pij", mu, mu))
        race._memo[key] = (m, second - np.outer(m, m))
    return race._memo[key]


def bhattacharyya(ma, Sa, mb, Sb) -> float:
    """Overlap of two Gaussian shapes, 0 to 100."""
    V = (Sa + Sb) / 2
    d = ma - mb
    _, ldV = np.linalg.slogdet(V)
    _, lda = np.linalg.slogdet(Sa)
    _, ldb = np.linalg.slogdet(Sb)
    D = d @ np.linalg.solve(V, d) / 8 + 0.5 * (ldV - 0.5 * (lda + ldb))
    return float(np.exp(-D) * 100)


def line_overlap(race: Race, a, b) -> float:
    key = ("overlap", frozenset([frozenset(a), frozenset(b)]))
    if key not in race._memo:
        race._memo[key] = bhattacharyya(*line_shape(race, a), *line_shape(race, b))
    return race._memo[key]


def acceptability(race: Race, L) -> dict[int, float]:
    """Average ballot position of each member among the line's own voters: each voter's ranking of
    the line's parties, scored 1 for first down to 0 for last, weighted."""
    key = ("accept", frozenset(L))
    if key not in race._memo:
        ps = sorted(L)
        if len(ps) == 1:
            race._memo[key] = {ps[0]: 1.0}
        else:
            m = np.isin(race.voters.first, ps)
            sub = race.voters.rank[m][:, ps]
            above = (sub[:, :, None] > sub[:, None, :]).sum(axis=2)  # line parties ranked above each
            score = 1 - above / (len(ps) - 1)
            ww = race.w[m] / race.w[m].sum()
            race._memo[key] = {p: float(ww @ score[:, k]) for k, p in enumerate(ps)}
    return race._memo[key]


def fit(race: Race, L) -> dict[int, float]:
    """Overlap of each member's shape with the line's shape, 0 to 100."""
    cm, cS = line_shape(race, L)
    return {p: bhattacharyya(race.shapes[0][p], race.shapes[1][p], cm, cS) for p in L}


def nominee(race: Race, r: Rules, L) -> int:
    """The line's most acceptable member to its own voters, by average ballot position (`acceptable`)
    or by shape overlap with the line (`fit`); ties to the larger party."""
    if len(L) == 1:
        return next(iter(L))
    score = acceptability(race, L) if r.rule == "acceptable" else fit(race, L)
    return max(L, key=lambda p: (round(score[p], 9), -race.pos[p]))


def ranked(race: Race, r: Rules, L) -> list[int]:
    """A line's parties in the nominee rule's order: the nominee, then the next most acceptable (or best
    fitting) member, and so on; ties to the larger party."""
    if len(L) == 1:
        return list(L)
    score = acceptability(race, frozenset(L)) if r.rule == "acceptable" else fit(race, frozenset(L))
    return sorted(L, key=lambda p: (-round(score[p], 9), race.pos[p]))


def nominees(race: Race, r: Rules, lines: list, noms: list | None = None) -> list[int]:
    return [nominee(race, r, L) for L in lines]


def prefer(race: Race, a: int, b: int) -> np.ndarray:
    """% of each first-choice party's voters (race weights) ranking party a above party b."""
    key = ("prefer", a, b)
    if key not in race._memo:
        above = race.voters.rank[:, a] < race.voters.rank[:, b]
        race._memo[key] = race.voters.F.T @ (above * race.w) / race._denom * 100
    return race._memo[key]


def rival(race: Race, r: Rules, lines: list, noms: list, i: int, tot: dict | None = None):
    """Index of the strongest rival of line i: the other line with the most votes under the current vote
    model (ties to the larger nominee party), or None when line i is the only line."""
    others = [j for j in range(len(lines)) if j != i]
    if not others:
        return None
    if tot is None:
        tot = totals(race, r, as_dict(lines, noms))
    return max(others, key=lambda j: (round(tot[noms[j]], 9), -race.pos[noms[j]]))


def follows(share: float) -> bool:
    """Ballot check: more than half of a party's voters rank its nominee above the strongest rival's."""
    return share > FOLLOW + 1e-9


def ballot_failures(race: Race, r: Rules, lines: list, noms: list, only: int | None = None):
    """Endorsers that fail the ballot check: (share, party, its line, strongest rival line), over every line or
    only line `only`."""
    tot = totals(race, r, as_dict(lines, noms))
    out = []
    for i, (L, n) in enumerate(zip(lines, noms)):
        if only is not None and i != only:
            continue
        j = rival(race, r, lines, noms, i, tot)
        if j is None:
            continue
        pref = prefer(race, n, noms[j])
        out += [(float(pref[p]), p, i, j) for p in L - {n} if not follows(pref[p])]
    return out


def after_move(race: Race, r: Rules, lines: list, p: int, i: int, j: int):
    """Lines and nominees after party p moves from line i to line j, and the index of p's new line."""
    new = [L - {p} if k == i else (L | {p} if k == j else L) for k, L in enumerate(lines)]
    keep = [k for k, L in enumerate(new) if L]
    moved = [new[k] for k in keep]
    return moved, nominees(race, r, moved), keep.index(j)


def passes_after_move(race: Race, r: Rules, lines: list, p: int, i: int, j: int) -> bool:
    """Whether party p, moved from line i to line j, passes the ballot check there: against the
    strongest rival of its new line, with every nominee recomputed. A party that becomes its new
    line's nominee endorses no one, so no check applies to it."""
    moved, mn, d = after_move(race, r, lines, p, i, j)
    return not any(f[1] == p for f in ballot_failures(race, r, moved, mn, only=d))


def ballot_move(race: Race, r: Rules, lines: list, noms: list):
    """The weakest follower that fails the ballot check and would pass it on its strongest rival's
    line, moving there: (party, from, to) or None."""
    fails = sorted(ballot_failures(race, r, lines, noms), key=lambda f: (f[0], race.pos[f[1]]))
    for _, p, i, j in fails:
        if passes_after_move(race, r, lines, p, i, j):
            return p, i, j
    return None


def best_merge(race: Race, r: Rules, lines: list, noms: list):
    """The pair of lines whose shapes overlap most, at least `r.floor`, that the ballot check would
    not undo at once (every member party of the merged line passes against the merged line's strongest
    rival): (i, j, overlap), or None."""
    pairs = sorted(((line_overlap(race, lines[i], lines[j]), i, j) for i, j in combinations(range(len(lines)), 2)),
                   key=lambda t: (-t[0], t[1], t[2]))
    for ov, i, j in pairs:
        if ov < r.floor - 1e-9:
            return None
        merged = lines[i] | lines[j]
        X = nominee(race, r, merged)
        trial = [L for k, L in enumerate(lines) if k not in (i, j)] + [merged]
        tn = [n for k, n in enumerate(noms) if k not in (i, j)] + [X]
        if not ballot_failures(race, r, trial, tn, only=len(trial) - 1):
            return i, j, ov
    return None


def form(race: Race, r: Rules, max_rounds: int = MAX_ROUNDS, steps: list | None = None):
    """Returns ({nominee: [nominee, endorsers in the rule's order...]}, settled, rounds). With `steps`, appends each
    event: ("merge", line a, line b, overlap) or ("move", party, from line, to line)."""
    lines = [frozenset([p]) for p in sorted(race.present, key=lambda p: race.pos[p])]
    noms = nominees(race, r, lines)
    settled, rnd = False, 0
    for rnd in range(1, max_rounds + 1):
        mv = ballot_move(race, r, lines, noms)
        if mv is not None:
            p, i, j = mv
            if steps is not None:
                steps.append(("move", p, lines[i], lines[j]))
            lines, noms, _ = after_move(race, r, lines, p, i, j)
            continue
        mg = best_merge(race, r, lines, noms)
        if mg is not None:
            i, j, ov = mg
            if steps is not None:
                steps.append(("merge", lines[i], lines[j], ov))
            merged = lines[i] | lines[j]
            lines = [L for k, L in enumerate(lines) if k not in (i, j)] + [merged]
            noms = nominees(race, r, lines)
            continue
        settled = True
        break
    return {n: ranked(race, r, L) for L, n in zip(lines, noms)}, settled, rnd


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
    def strongest_rival(ls: dict[int, list[int]], X: int):
        tot = totals(race, r, ls)
        others = [Y for Y in ls if Y != X]
        return max(others, key=lambda Y: (round(tot[Y], 9), -race.pos[Y])) if others else None

    def share_above(m: int, X: int, R: int) -> float:
        v = race.voters.first == m
        return float(100 * race.w[v] @ (race.voters.rank[v, X] < race.voters.rank[v, R]) / race.w[v].sum())

    for X, ms in lines.items():
        R = strongest_rival(lines, X)
        if R is None:
            continue
        for m in ms[1:]:
            share = share_above(m, X, R)
            if follows(share):
                continue
            # A failing endorser stays unless it would pass on R's line, both lines' nominees and the
            # new line's strongest rival recomputed after the move.
            rest, dest = [p for p in ms if p != m], lines[R] + [m]
            moved = {k: v for k, v in lines.items() if k not in (X, R)}
            for L in (rest, dest):
                n = nominee(race, r, frozenset(L))
                moved[n] = [n] + [q for q in L if q != n]
            N = nominee(race, r, frozenset(dest))
            R2 = strongest_rival(moved, N)
            if N == m or R2 is None or follows(share_above(m, N, R2)):
                bad.append(f"ballot check: {share:.1f}% of {m}'s voters rank {X} above {R}, the strongest rival, "
                           f"and it would pass on {R}'s line")
    ls = [frozenset(ms) for ms in lines.values()]
    if best_merge(race, r, ls, [ms[0] for ms in lines.values()]) is not None:
        bad.append("two lines clear the floor and the ballot check would keep them together: they should have merged")
    return bad
