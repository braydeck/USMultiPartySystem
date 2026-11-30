#!/usr/bin/env python3
"""
Tests for fusion coalition formation (analysis/fusion/coalitions.py): parties merge by closeness until
every line clears the bar, an endorser its voters won't follow moves to the line they follow, `violations`
catches a broken result, and formation settles on the survey ballots.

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


def race_from(ballots: list[tuple[float, list[int]]], P: int, order: list[int], closeness) -> C.Race:
    """A synthetic race: (weight, full ranking) per voter type, and a P x P closeness matrix."""
    w = np.array([b[0] for b in ballots], dtype=float)
    rank = np.zeros((len(ballots), P), dtype=int)
    for i, (_, r) in enumerate(ballots):
        rank[i, r] = np.arange(P)
    first = np.argmin(rank, axis=1)
    fp = np.bincount(first, weights=w, minlength=P)

    def split(mask):
        cand = [p for p in range(P) if mask >> p & 1]
        vote = np.asarray(cand)[np.argmin(rank[:, cand], axis=1)]
        M = np.zeros((P, P))
        np.add.at(M, (first, vote), w)
        return M / np.where(fp > 0, fp, 1)[:, None] * 100

    return C.Race(fp / fp.sum() * 100, order, np.asarray(closeness, dtype=float), split)


# Four parties on a line 0-1-2-3; 0 and 1 close, 2 and 3 close.
CLOSE4 = [[0, 30, 5, 0], [30, 0, 10, 2], [5, 10, 0, 40], [0, 2, 40, 0]]
SPECTRUM = [(30, [0, 1, 2, 3]), (20, [1, 0, 2, 3]), (15, [2, 3, 1, 0]), (35, [3, 2, 1, 0])]


def test_bar_sets_how_many_lines():
    # Six parties of equal size; natural partners 0-1, 2-3, 4-5; the 0-1 and 2-3 lines are closer
    # to each other than either is to 4-5.
    close = np.zeros((6, 6))
    for a, b, c in ((0, 1, 30), (2, 3, 30), (4, 5, 30), (1, 2, 10), (3, 4, 5)):
        close[a, b] = close[b, a] = c
    ballots = [(1, [p] + [q for q in range(6) if q != p]) for p in range(6)]
    race = race_from(ballots, 6, list(range(6)), close)
    assert sorted(map(sorted, C.build(race, 10))) == [[0, 1], [2, 3], [4, 5]]  # partners start together
    assert sorted(map(sorted, C.build(race, 40))) == [[0, 1, 2, 3], [4, 5]]   # the closer lines merge
    assert len(C.build(race, 99)) == 2  # merging stops at two lines


def test_small_party_joins_closest_line():
    # Party 4 (3%) is closest to 0, though 3 is larger.
    close = np.zeros((5, 5))
    close[0, 4] = close[4, 0] = 20
    close[3, 4] = close[4, 3] = 5
    close[2, 3] = close[3, 2] = 1
    ballots = [(30, [0, 4, 1, 2, 3]), (25, [1, 0, 4, 2, 3]), (17, [2, 3, 1, 0, 4]), (25, [3, 2, 4, 1, 0]),
               (3, [4, 0, 1, 2, 3])]
    race = race_from(ballots, 5, [0, 1, 2, 3, 4], close)
    lines = C.build(race, 10)
    assert frozenset([0, 4]) in lines, lines


def test_unfollowed_endorser_moves():
    # 0 and 1 are close in factor space, but 1's voters rank 2 above 0.
    close = [[0, 50, 0], [50, 0, 10], [0, 10, 0]]
    ballots = [(55, [0, 1, 2]), (10, [1, 2, 0]), (35, [2, 1, 0])]
    race = race_from(ballots, 3, [0, 2, 1], close)
    assert sorted(map(sorted, C.build(race, 30))) == [[0, 1], [2]]
    r = C.Rules("electability", 30, 60)
    lines, ok, _ = C.form(race, r)
    assert ok and lines == {0: [0], 2: [2, 1]}, lines  # 1 moves to the line its voters follow
    assert not C.violations(race, r, lines)
    off, _, _ = C.form(race, C.Rules("electability", 30, 0))
    assert off == {0: [0, 1], 2: [2]}, off  # with the check off, closeness alone decides
    # Split evenly between 0 and 2, party 1 has no better line to move to and stays.
    split = [(55, [0, 1, 2]), (5, [1, 2, 0]), (5, [1, 0, 2]), (35, [2, 1, 0])]
    race = race_from(split, 3, [0, 2, 1], close)
    assert C.form(race, r)[0] == {0: [0, 1], 2: [2]}


def test_nominee_rule():
    race = race_from(SPECTRUM, 4, [1, 0, 2, 3], CLOSE4)
    line = frozenset([0, 1])  # 0 has 30% of first preferences, 1 has 20% and is first in the strength order
    assert C.nominee(race, C.Rules("electability", 15, 0), line) == 1
    assert C.nominee(race, C.Rules("size", 15, 0), line) == 0
    # The most electable member needs half the first preferences of the line's largest party.
    small = race_from([(40, [0, 1, 2, 3]), (8, [1, 0, 2, 3]), (22, [2, 3, 1, 0]), (30, [3, 2, 1, 0])], 4,
                      [1, 0, 2, 3], CLOSE4)
    assert C.nominee(small, C.Rules("electability", 15, 0), frozenset([0, 1])) == 0  # 8% < half of 40%


def test_violations_catch_each_failure():
    close = [[0, 50, 0], [50, 0, 10], [0, 10, 0]]
    ballots = [(55, [0, 1, 2]), (10, [1, 2, 0]), (35, [2, 1, 0])]
    race = race_from(ballots, 3, [0, 2, 1], close)
    r = C.Rules("electability", 30, 60)
    assert any(m.startswith("followability") for m in C.violations(race, r, {0: [0, 1], 2: [2]}))
    assert any("partition" in m for m in C.violations(race, r, {0: [0], 2: [2]}))
    assert any("pick" in m for m in C.violations(race, r, {1: [1, 0], 2: [2]}))
    race4 = race_from(SPECTRUM, 4, [0, 1, 2, 3], CLOSE4)
    assert any("under the bar" in m for m in C.violations(race4, C.Rules("size", 25, 60), {0: [0], 1: [1], 3: [3, 2]}))


def test_survey_ballots_settle_and_hold():
    """National race and five states, every bar and followability level under both rules: every race
    settles and passes `violations`. With two national lines, Conservative and Nationalist share one."""
    sys.path.insert(0, str(HERE.parents[1] / "scripts"))
    import fusion_plurality as FP
    rank, post, t, state = FP.load_ballots()
    w = FP.stop_weights(post, t, FP.STOP)
    A = FP.overlap()
    close = (A + A.T) / 2
    picks = [np.arange(len(w))] + [np.flatnonzero(state == s) for s in sorted(set(state))[::10]]
    for ix in picks:
        fp = np.bincount(np.argmin(rank[ix], axis=1), weights=w[ix], minlength=FP.P)
        memo: dict = {}
        for rule in FP.GRID["rule"]:
            race = FP.make_race(rank[ix], w[ix], FP.strength_order(fp, rule, rank[ix], w[ix])[0], memo, close)
            for V, F in itertools.product(FP.GRID["V"], FP.GRID["F"]):
                r = C.Rules(rule, V, F)
                lines, ok, _ = C.form(race, r)
                assert ok, (rule, V, F)
                assert not C.violations(race, r, lines), (rule, V, F, C.violations(race, r, lines))
    fp = np.bincount(np.argmin(rank, axis=1), weights=w, minlength=FP.P)
    race = FP.make_race(rank, w, FP.strength_order(fp, "electability", rank, w)[0], {}, close)
    lines = C.build(race, 40)
    assert len(lines) == 2 and any({FP.IDX["CON"], FP.IDX["NAT"]} <= L for L in lines), lines


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_")]
    for n, f in tests:
        f()
        print(f"ok  {n}")
    print(f"{len(tests)} passed")
