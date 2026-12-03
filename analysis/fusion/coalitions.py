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

  1. Ballot check. An endorsing party fewer than half of whose voters vote for its line's nominee
     moves to the line whose nominee more of them vote for. One move per round, weakest follower
     first.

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
  merged into it: eight parties on one line).

Nominee: the member most acceptable to the line's own voters (voters whose favorite party is on the
line), by one of two measures. `acceptable`: average ballot position, each voter's ranking of the
line's parties scored 1 for first down to 0 for last. `fit`: the member whose shape overlaps the
line's shape most. Ties go to the larger party. A party that joins a line can become its nominee if
it is the line's most acceptable member.

Rules tried and dropped for the nominee: the line's largest party (a party the ballot check moved
onto another line became that line's nominee by size); the head-to-head winner over all voters, from
a party at least half the largest's size (replaced by acceptability to the coalition's own voters);
barring a moved party from taking the nomination (a patch, made unnecessary by acceptability).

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


@dataclass(frozen=True)
class Rules:
    rule: str     # "acceptable" | "fit"
    model: str    # "rank" | "split"
    pull: float   # 0..1, share of non-following endorser voters who follow the endorsement anyway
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


def ballot_move(race: Race, r: Rules, lines: list, noms: list):
    """The weakest follower below FOLLOW with a line its voters prefer: (party, from, to) or None."""
    M = matrix(race, r, as_dict(lines, noms))
    move = None
    for i, (L, n) in enumerate(zip(lines, noms)):
        for p in L - {n}:
            if M[p, n] >= FOLLOW - 1e-9:
                continue
            opts = [(M[p, m], j) for j, m in enumerate(noms) if j != i]
            if not opts:
                continue
            s, j = max(opts)
            if s > M[p, n] + 1e-9 and (move is None or (M[p, n], race.pos[p]) < move[0]):
                move = ((M[p, n], race.pos[p]), p, i, j)
    return None if move is None else move[1:]


def best_merge(race: Race, r: Rules, lines: list, noms: list):
    """The pair of lines whose shapes overlap most, at least `r.floor`, that the ballot check would
    not undo at once (no member party has under half its voters on the merged nominee and more on
    another): (i, j, overlap), or None."""
    pairs = sorted(((line_overlap(race, lines[i], lines[j]), i, j) for i, j in combinations(range(len(lines)), 2)),
                   key=lambda t: (-t[0], t[1], t[2]))
    for ov, i, j in pairs:
        if ov < r.floor - 1e-9:
            return None
        merged = lines[i] | lines[j]
        X = nominee(race, r, merged)
        trial = [L for k, L in enumerate(lines) if k not in (i, j)] + [merged]
        tn = [n for k, n in enumerate(noms) if k not in (i, j)] + [X]
        Mt = matrix(race, r, as_dict(trial, tn))
        if not any(Mt[p, X] < FOLLOW - 1e-9 and any(Mt[p, n] > Mt[p, X] + 1e-9 for n in tn[:-1])
                   for p in merged if p != X):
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
            new = [L - {p} if k == i else (L | {p} if k == j else L) for k, L in enumerate(lines)]
            keep = [k for k, L in enumerate(new) if L]
            lines = [new[k] for k in keep]
            noms = nominees(race, r, lines)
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
    M = matrix(race, r, lines)
    for X, ms in lines.items():
        for m in ms[1:]:
            if M[m, X] < FOLLOW - 1e-9 and max(M[m, n] for n in lines) > M[m, X] + 1e-9:
                bad.append(f"ballot check: {M[m, X]:.1f}% of {m}'s voters vote {X}, and more vote for another line")
    ls = [frozenset(ms) for ms in lines.values()]
    if best_merge(race, r, ls, [ms[0] for ms in lines.values()]) is not None:
        bad.append("two lines clear the floor and the ballot check would keep them together: they should have merged")
    return bad
