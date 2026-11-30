#!/usr/bin/env python3
"""
Tests for the three fusion gates (analysis/fusion/coalitions.py): viability, senior partner and
followability hold on every line `form` returns, `violations` catches a line that breaks each one,
and formation settles on the survey ballots.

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


def race_from(ballots: list[tuple[float, list[int]]], P: int, order: list[int]) -> C.Race:
    """A synthetic race: (weight, full ranking) per voter type."""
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

    return C.Race(fp / fp.sum() * 100, order, split)


def gates(rule="electability", V=10, S=0.5, F=60, P=4, w=None):
    return C.Gates(rule, V, S, F, tuple(w or [1.0] * P))


# Parties 0 big (40%), 1 tiny and broadly liked (4%), 2 (30%), 3 (26%). Every 0 voter ranks 1 second,
# so 1 would carry 0's line on followability alone; 1 is first in the electability order.
SMALL_HEAD = [(40, [0, 1, 2, 3]), (4, [1, 0, 2, 3]), (30, [2, 3, 1, 0]), (26, [3, 2, 1, 0])]


def test_viability_blocks_tiny_head():
    race = race_from(SMALL_HEAD, 4, order=[1, 0, 2, 3])
    lines, ok, _ = C.form(race, gates(V=10, S=0.0))
    assert ok
    assert not C.violations(race, gates(V=10, S=0.0), lines)
    assert 1 not in lines or len(lines[1]) == 1, lines
    # With viability off and no senior-partner bar, the tiny party could head the big one's line.
    assert C.eligible(race, gates(V=0, S=0.0), 1, frozenset([0, 1]))
    assert not C.eligible(race, gates(V=10, S=0.0), 1, frozenset([0, 1]))


def test_senior_partner_blocks_junior_head():
    race = race_from(SMALL_HEAD, 4, order=[1, 0, 2, 3])
    g = gates(V=0, S=0.5)
    lines, ok, _ = C.form(race, g)
    assert ok and not C.violations(race, g, lines)
    assert not (1 in lines and 0 in lines[1]), lines
    assert not C.eligible(race, g, 1, frozenset([0, 1]))


def test_followability_threshold():
    # 55% of party 1's voters go to 0 when 1 stands down, 45% to 3; parties 2 and 3 sit apart.
    ballots = [(40, [0, 1, 2, 3]), (11, [1, 0, 3, 2]), (9, [1, 3, 0, 2]), (20, [2, 3, 1, 0]), (20, [3, 2, 1, 0])]
    race = race_from(ballots, 4, order=[0, 1, 2, 3])
    assert abs(C.follow_share(race, 1, 0, frozenset([0, 1])) - 55.0) < 1e-9
    line = frozenset([0, 1])
    assert not C.eligible(race, gates(F=60, V=0, S=0.5), 0, line)
    assert C.eligible(race, gates(F=50, V=0, S=0.5), 0, line)
    for g in (gates(F=60, V=0, S=0.5), gates(F=50, V=0, S=0.5)):
        assert not C.violations(race, g, C.form(race, g)[0])


def test_willingness():
    # Every party-1 voter goes to 0 when 1 stands down.
    ballots = [(50, [0, 1, 2]), (20, [1, 0, 2]), (30, [2, 1, 0])]
    race = race_from(ballots, 3, order=[0, 1, 2])
    line = frozenset([0, 1])
    assert C.eligible(race, gates(P=3, V=0, S=0, w=[1.0, 1.0, 1.0]), 0, line)
    assert not C.eligible(race, gates(P=3, V=0, S=0, w=[1.0, 0.0, 1.0]), 0, line)
    never, _, _ = C.form(race, gates(P=3, V=0, S=0, w=[1.0, 0.0, 1.0]))
    assert all(1 not in ms[1:] for ms in never.values()), never
    assert C.bar(60, 0.5) == 80 and C.bar(60, 1.0) == 60


def test_violations_catch_each_gate():
    race = race_from(SMALL_HEAD, 4, order=[1, 0, 2, 3])
    bad = {1: [1, 0], 2: [2], 3: [3]}
    msgs = C.violations(race, gates(V=10, S=0.5), bad)
    assert any(m.startswith("viability") for m in msgs), msgs
    assert any(m.startswith("senior partner") for m in msgs), msgs
    unfollowed = {2: [2, 0], 1: [1], 3: [3]}  # 0's voters rank 2 third
    assert any(m.startswith("followability") for m in C.violations(race, gates(V=0, S=0), unfollowed))
    assert any("partition" in m for m in C.violations(race, gates(), {0: [0], 1: [1]}))
    assert any("every party" in m for m in C.violations(race, gates(V=0, S=0, F=0), {0: [0, 1, 2, 3]}))


def test_survey_ballots_settle_and_hold_gates():
    """National race and five states, at every viability x senior partner x followability setting
    under both rules: every race settles and no line breaks a gate. At the defaults the Libertarian
    nominee does not head a line Nationalist joins."""
    sys.path.insert(0, str(HERE.parents[1] / "scripts"))
    import fusion_plurality as FP
    rank, post, t, state = FP.load_ballots()
    w = FP.stop_weights(post, t, FP.STOP)
    picks = [np.arange(len(w))] + [np.flatnonzero(state == s) for s in sorted(set(state))[::10]]
    for ix in picks:
        fp = np.bincount(np.argmin(rank[ix], axis=1), weights=w[ix], minlength=FP.P)
        memo: dict = {}
        for rule in FP.GRID["rule"]:
            race = FP.make_race(rank[ix], w[ix], FP.strength_order(fp, rule, rank[ix], w[ix])[0], memo)
            for V, S, F in itertools.product(FP.GRID["V"], FP.GRID["S"], FP.GRID["F"]):
                g = C.Gates(rule, V, S, F, tuple([1.0] * FP.P))
                lines, ok, _ = C.form(race, g)
                assert ok, (rule, V, S, F)
                assert not C.violations(race, g, lines), (rule, V, S, F, C.violations(race, g, lines))
    fp = np.bincount(np.argmin(rank, axis=1), weights=w, minlength=FP.P)
    race = FP.make_race(rank, w, FP.strength_order(fp, "electability", rank, w)[0], {})
    d = FP.DEFAULT
    lines, _, _ = C.form(race, C.Gates(d["rule"], d["V"], d["S"], d["F"], tuple([1.0] * FP.P)))
    assert FP.IDX["NAT"] not in lines.get(FP.IDX["LP"], []), FP.lines_str(lines)


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_")]
    for n, f in tests:
        f()
        print(f"ok  {n}")
    print(f"{len(tests)} passed")
