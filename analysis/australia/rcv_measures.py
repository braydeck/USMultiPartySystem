"""
Shared single-winner measures for real ranked ballots: IRV (optional preferential, exhausted
ballots drop out), the pairwise matrix with unranked candidates tied at the bottom, the Condorcet
winner, ranked pairs, the Smith set, a cycle flag, and the effective number of candidates on first
preferences. Every dataset script in analysis/australia/ builds its contest records with
`contest_record` so the pooled test in irv_condorcet_report.py reads one schema.

Ballots are aggregated: `rank` is a U×C integer matrix holding each unique ballot's position for
every candidate (0 = first preference, C = unranked) and `count` the weight of that ballot.
"""
from __future__ import annotations

import itertools
from collections import defaultdict
from typing import Iterable, Sequence

import numpy as np

SEED = 42


def rank_matrix(rankings: Iterable[Sequence[int]], n_candidates: int) -> np.ndarray:
    """Rankings as candidate-index sequences (most preferred first) → U×C position matrix."""
    rows = list(rankings)
    out = np.full((len(rows), n_candidates), n_candidates, dtype=np.int16)
    for i, r in enumerate(rows):
        for pos, c in enumerate(r):
            out[i, c] = pos
    return out


def aggregate(rankings: Iterable[Sequence[int]], weights: Iterable[float] | None = None):
    """Collapse identical rankings. Returns (list of unique ranking tuples, counts array)."""
    acc: dict[tuple, float] = defaultdict(float)
    if weights is None:
        for r in rankings:
            acc[tuple(r)] += 1.0
    else:
        for r, w in zip(rankings, weights):
            acc[tuple(r)] += float(w)
    keys = [k for k in acc if len(k) > 0]
    return keys, np.array([acc[k] for k in keys], dtype=float)


def first_preferences(rank: np.ndarray, count: np.ndarray) -> np.ndarray:
    """Weight of ballots whose first preference is each candidate (ballots ranking nobody excluded)."""
    has = rank.min(axis=1) < rank.shape[1]
    return np.bincount(rank[has].argmin(axis=1), weights=count[has], minlength=rank.shape[1])


def effective_candidates(first_pref: np.ndarray) -> float:
    s = first_pref / first_pref.sum()
    return float(1 / np.sum(s ** 2))


def irv(rank: np.ndarray, count: np.ndarray, tie_order: Sequence[int] | None = None):
    """Single-winner IRV with exhausted ballots dropping out. A candidate wins on a majority of
    continuing ballots or as the last one standing. Exact ties for last are broken by the most
    recent earlier round in which the tied candidates differed, then by `tie_order` (lowest
    position eliminated first; default: candidate index). Returns (winner, rounds)."""
    C = rank.shape[1]
    tie_order = list(tie_order) if tie_order is not None else list(range(C))
    active = [c for c in range(C)]
    history: list[np.ndarray] = []
    rounds = []
    total = float(count.sum())
    while True:
        sub = rank[:, active]
        best = sub.min(axis=1)
        live = best < C
        tally = np.zeros(C)
        np.add.at(tally, np.asarray(active)[sub[live].argmin(axis=1)], count[live])
        cont = tally[active].sum()
        history.append(tally)
        lead = max(active, key=lambda c: tally[c])
        rounds.append({"tally": {c: float(tally[c]) for c in active}, "continuing": float(cont),
                       "exhausted": total - float(cont)})
        if tally[lead] * 2 > cont or len(active) == 1:
            return lead, rounds
        low = min(tally[c] for c in active)
        tied = [c for c in active if tally[c] == low]
        for past in reversed(history[:-1]):
            if len(tied) == 1:
                break
            m = min(past[c] for c in tied)
            tied = [c for c in tied if past[c] == m]
        loser = min(tied, key=tie_order.index)
        active.remove(loser)
        rounds[-1]["eliminated"] = loser


def pairwise(rank: np.ndarray, count: np.ndarray) -> np.ndarray:
    """P[a, b] = weight of ballots ranking a above b; an unranked candidate sits below every ranked
    one, and two unranked candidates are tied (no preference)."""
    C = rank.shape[1]
    P = np.zeros((C, C))
    for a, b in itertools.permutations(range(C), 2):
        P[a, b] = count[rank[:, a] < rank[:, b]].sum()
    return P


def condorcet_winner(P: np.ndarray) -> int | None:
    C = P.shape[0]
    for a in range(C):
        if all(P[a, b] > P[b, a] for b in range(C) if b != a):
            return a
    return None


def smith_set(P: np.ndarray) -> list[int]:
    """Candidates that reach every other candidate through beats-or-ties steps (P[a,b] ≥ P[b,a])."""
    C = P.shape[0]
    reach = np.array([[a == b or P[a, b] >= P[b, a] for b in range(C)] for a in range(C)])
    for k in range(C):
        reach |= reach[:, [k]] & reach[[k], :]
    return [a for a in range(C) if reach[a].all()]


def ranked_pairs(P: np.ndarray, tie_order: Sequence[int] | None = None) -> int:
    """Tideman ranked pairs on winning margins; equal margins lock in `tie_order` of the winner."""
    C = P.shape[0]
    tie_order = list(tie_order) if tie_order is not None else list(range(C))
    pairs = [(P[a, b] - P[b, a], a, b) for a, b in itertools.permutations(range(C), 2) if P[a, b] > P[b, a]]
    pairs.sort(key=lambda t: (-t[0], tie_order.index(t[1]), tie_order.index(t[2])))
    locked: dict[int, set] = {c: set() for c in range(C)}

    def reaches(x, y):
        stack, seen = [x], set()
        while stack:
            n = stack.pop()
            if n == y:
                return True
            if n not in seen:
                seen.add(n)
                stack.extend(locked[n])
        return False

    for _, a, b in pairs:
        if not reaches(b, a):
            locked[a].add(b)
    beaten = {b for a in range(C) for b in locked[a]}
    return min((c for c in range(C) if c not in beaten), key=tie_order.index)


def complete_by_resampling(rank: np.ndarray, count: np.ndarray, rng: np.random.Generator | None = None):
    """Complete truncated ballots within one contest. A ballot is complete when it ranks at least
    C−1 candidates. Each truncated ballot (count must be integer ballots) draws a donor from the
    complete ballots that share its first preference, weighted by count, and appends the donor's
    order of the candidates it left unranked. Ballots with no donor stay as cast.
    Returns (rank, count, n_completed, n_without_donor)."""
    rng = rng or np.random.default_rng(SEED)
    C = rank.shape[1]
    n_ranked = (rank < C).sum(axis=1)
    complete = n_ranked >= C - 1
    first = np.where(n_ranked > 0, rank.argmin(axis=1), -1)
    donors = {f: np.flatnonzero(complete & (first == f)) for f in range(C)}
    out_rows, out_counts = [rank[complete]], [count[complete]]
    n_done = n_none = 0
    for i in np.flatnonzero(~complete):
        n = int(round(count[i]))
        d = donors.get(int(first[i]), np.array([], dtype=int))
        if n_ranked[i] == 0 or len(d) == 0:
            out_rows.append(rank[i:i + 1])
            out_counts.append(count[i:i + 1])
            n_none += n
            continue
        p = count[d] / count[d].sum()
        picks = np.bincount(rng.choice(len(d), size=n, p=p), minlength=len(d))
        base = rank[i]
        unranked = np.flatnonzero(base == C)
        for j in np.flatnonzero(picks):
            row = base.copy()
            donor = rank[d[j]]
            order = unranked[np.argsort(donor[unranked], kind="stable")]
            for k, c in enumerate(order):
                row[c] = n_ranked[i] + k
            out_rows.append(row[None, :])
            out_counts.append(np.array([float(picks[j])]))
        n_done += n
    return np.vstack(out_rows), np.concatenate(out_counts), n_done, n_none


def contest_record(dataset: str, election: str, contest: str, candidates: Sequence[str],
                   rank: np.ndarray, count: np.ndarray, version: str = "as_cast",
                   tie_order: Sequence[int] | None = None, **extra) -> dict:
    """The one schema every dataset script writes. Shares are percent of ballots with a first
    preference; pairwise holds raw weights (a over b)."""
    fp = first_preferences(rank, count)
    n = float(fp.sum())
    P = pairwise(rank, count)
    cw = condorcet_winner(P)
    rp = ranked_pairs(P, tie_order)
    iw, rounds = irv(rank, count, tie_order)
    smith = smith_set(P)
    name = list(candidates)
    return {
        "dataset": dataset, "election": str(election), "contest": contest, "version": version,
        "nBallots": round(n, 3), "candidates": name,
        "firstPref": {name[c]: round(float(fp[c]) / n * 100, 3) for c in range(len(name))},
        "enc": round(effective_candidates(fp), 4),
        "irvWinner": name[iw], "irvRounds": len(rounds),
        "irvFinalExhaustedPct": round(rounds[-1]["exhausted"] / float(count.sum()) * 100, 3),
        "condorcetWinner": name[cw] if cw is not None else None,
        "rankedPairsWinner": name[rp],
        "cycle": cw is None,
        "smithSet": [name[c] for c in smith],
        "cwFirstPrefBelowThird": (float(fp[cw]) / n < 1 / 3) if cw is not None else None,
        "divergent": name[iw] != name[rp],
        "pairwise": {name[a]: {name[b]: round(float(P[a, b]), 3) for b in range(len(name)) if b != a}
                     for a in range(len(name))},
        **extra,
    }
