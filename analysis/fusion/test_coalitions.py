#!/usr/bin/env python3
"""
Tests for fusion coalition formation (analysis/fusion/coalitions.py): natural partners start together,
the smallest line joins its closest until a coalition has a majority, an endorser its voters won't
follow moves, both nominee rules, the split vote and endorsement pull, `violations`, and settling on
the survey ballots.

    python3 analysis/fusion/test_coalitions.py     (pytest also collects it, if installed)
"""
from __future__ import annotations

import itertools
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import coalitions as C  # noqa: E402


def race_from(ballots, P, closeness, order=None, prob=None) -> C.Race:
    """A synthetic race: (weight, full ranking) per voter type. Membership probabilities default to
    0.7 / 0.2 / 0.1 over each type's top three."""
    w = np.array([b[0] for b in ballots], dtype=float)
    rank = np.zeros((len(ballots), P), dtype=int)
    for i, (_, r) in enumerate(ballots):
        rank[i, r] = np.arange(P)
    if prob is None:
        prob = np.zeros((len(ballots), P))
        for i, (_, r) in enumerate(ballots):
            prob[i, r[:3]] = [0.7, 0.2, 0.1][:len(r[:3])]
    return C.Race(C.Voters(rank, np.asarray(prob, float)), w, np.asarray(closeness, float), order)


def sym(P, pairs):
    M = np.zeros((P, P))
    for a, b, c in pairs:
        M[a, b] = M[b, a] = c
    return M


RANK0 = C.Rules("size", "rank", 0)


def test_natural_partners_start_together():
    close = sym(4, [(0, 1, 30), (2, 3, 25), (1, 2, 10)])
    race = race_from([(30, [0, 1, 2, 3]), (25, [1, 0, 2, 3]), (25, [2, 3, 1, 0]), (20, [3, 2, 1, 0])], 4, close)
    assert sorted(map(sorted, C.natural_partners(race))) == [[0, 1], [2, 3]]


def test_smallest_joins_closest_until_majority():
    # Six parties; natural partners 0-1 (30%) and 4-5 (45%). 2 (15%) and 3 (10%) are closer to 0-1.
    close = sym(6, [(0, 1, 30), (4, 5, 30), (1, 2, 12), (2, 3, 8), (3, 4, 4)])
    ballots = [(15, [0, 1, 2, 3, 4, 5]), (15, [1, 0, 2, 3, 4, 5]), (15, [2, 1, 3, 0, 4, 5]),
               (10, [3, 2, 1, 0, 4, 5]), (25, [4, 5, 3, 2, 1, 0]), (20, [5, 4, 3, 2, 1, 0])]
    race = race_from(ballots, 6, close)
    lines, ok, _ = C.form(race, RANK0)
    assert ok and not C.violations(race, RANK0, lines), lines
    assert sorted(map(sorted, lines.values())) == [[0, 1, 2, 3], [4, 5]], lines
    # Once a line holds a majority, nobody else merges.
    big = [(60, [0, 1, 2, 3]), (10, [1, 0, 2, 3]), (20, [2, 3, 1, 0]), (10, [3, 2, 1, 0])]
    race = race_from(big, 4, sym(4, [(0, 1, 30), (1, 2, 1)]))
    lines, ok, _ = C.form(race, RANK0)
    assert ok and lines == {0: [0, 1], 2: [2], 3: [3]}, lines


def test_unfollowed_endorser_moves():
    # 0 and 1 are natural partners in factor space, but 1's voters rank 2 above 0.
    close = sym(3, [(0, 1, 50), (1, 2, 10)])
    race = race_from([(45, [0, 1, 2]), (10, [1, 2, 0]), (45, [2, 1, 0])], 3, close)
    assert C.natural_partners(race)[0] == frozenset([0, 1])
    lines, ok, _ = C.form(race, RANK0)
    assert ok and lines == {0: [0], 2: [2, 1]}, lines


def test_nominee_rules():
    race = race_from([(40, [0, 1, 2]), (25, [1, 0, 2]), (35, [2, 1, 0])], 3, sym(3, [(0, 1, 30)]), order=[1, 0, 2])
    line = frozenset([0, 1])
    assert C.nominee(race, C.Rules("size", "rank", 0), line) == 0
    assert C.nominee(race, C.Rules("electability", "rank", 0), line) == 1  # first head-to-head, 25 >= 20
    small = race_from([(48, [0, 1, 2]), (8, [1, 0, 2]), (44, [2, 1, 0])], 3, sym(3, [(0, 1, 30)]), order=[1, 0, 2])
    assert C.nominee(small, C.Rules("electability", "rank", 0), line) == 0  # 8% < half of 48%


def test_split_vote_and_pull():
    # Party 2 has no nominee; its voters rank 0 then 1, with probabilities 0.6 / 0.3 / 0.1.
    prob = [[0.9, 0.1, 0], [0.1, 0.9, 0], [0.3, 0.1, 0.6]]
    race = race_from([(40, [0, 1, 2]), (40, [1, 0, 2]), (20, [2, 0, 1])], 3, np.zeros((3, 3)), prob=prob)
    lines = {0: [0], 1: [1, 2]}
    assert abs(C.totals(race, C.Rules("size", "rank", 0), lines)[0] - 60) < 1e-6
    assert abs(C.totals(race, C.Rules("size", "split", 0), lines)[0] - 55) < 1e-4   # 20 x 0.3/0.4
    # Pull 50%: half of 2's voters who would not vote 1 (its endorsement) do so anyway.
    assert abs(C.totals(race, C.Rules("size", "rank", 0.5), lines)[1] - 50) < 1e-6


def test_violations_catch_each_failure():
    close = sym(3, [(0, 1, 50), (1, 2, 10)])
    race = race_from([(45, [0, 1, 2]), (10, [1, 2, 0]), (45, [2, 1, 0])], 3, close)
    assert any(m.startswith("ballot check") for m in C.violations(race, RANK0, {0: [0, 1], 2: [2]}))
    assert any("partition" in m for m in C.violations(race, RANK0, {0: [0], 2: [2]}))
    assert any("pick" in m for m in C.violations(race, RANK0, {1: [1, 0], 2: [2]}))
    race4 = race_from([(30, [0, 1, 2, 3]), (25, [1, 0, 2, 3]), (25, [2, 3, 1, 0]), (20, [3, 2, 1, 0])], 4,
                      sym(4, [(0, 1, 30), (2, 3, 25)]))
    assert any("majority" in m for m in C.violations(race4, RANK0, {0: [0], 1: [1], 2: [2], 3: [3]}))


def test_survey_ballots_settle_and_hold():
    """National race and five states, every setting: every race settles and passes `violations`.
    Nationally under the most-electable rule, Conservative and Nationalist share a line and
    Libertarian is not on it."""
    sys.path.insert(0, str(HERE.parents[1] / "scripts"))
    import fusion_plurality as FP
    rank, post, t, state = FP.load_ballots()
    prob, inside = FP.load_extras()
    w = FP.stop_weights(post, t, FP.STOP)
    first = np.argmin(rank, axis=1)
    natA = FP.overlap(first, w, inside)
    picks = [np.arange(len(w))] + [np.flatnonzero(state == s) for s in sorted(set(state))[::10]]
    for ix in picks:
        V = C.Voters(rank[ix], prob[ix])
        A = FP.overlap(V.first, w[ix], inside[ix], natA, np.bincount(V.first, minlength=FP.P)) if len(ix) < len(w) else natA
        fp = np.bincount(V.first, weights=w[ix], minlength=FP.P)
        race = C.Race(V, w[ix], (A + A.T) / 2, FP.strength_order(fp, "electability", rank[ix], w[ix])[0])
        for st in (x for x in FP.settings() if x["scope"] == "state"):
            r = FP.rules_for(st)
            lines, ok, _ = C.form(race, r)
            assert ok, st
            assert not C.violations(race, r, lines), (st, C.violations(race, r, lines))
        if len(ix) == len(w):
            lines, _, _ = C.form(race, FP.rules_for(FP.DEFAULT))
            line_of = {m: n for n, ms in lines.items() for m in ms}
            assert line_of[FP.IDX["CON"]] == line_of[FP.IDX["NAT"]] != line_of[FP.IDX["LP"]], FP.lines_str(lines)


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_")]
    for n, f in tests:
        f()
        print(f"ok  {n}")
    print(f"{len(tests)} passed")
