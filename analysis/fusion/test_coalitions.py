#!/usr/bin/env python3
"""
Tests for fusion coalition formation (analysis/fusion/coalitions.py): coalition shapes pool their
parties' voters, the lines whose shapes overlap most merge until no pair clears the overlap floor, the
ballot check against the strongest rival line (a failing endorser moves to that line only if it would pass
there, so a party whose move changes the nominee does not flip between lines; a lone candidate who cannot
win does not veto a merger), both nominee rules (average ballot position, shape fit), the
split vote and endorsement pull (100% = voters follow their party's line), `violations`, and settling on
the survey ballots.

    python3 analysis/fusion/test_coalitions.py     (pytest also collects it, if installed)
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import coalitions as C  # noqa: E402


def race_from(ballots, P, centers=None, spreads=None, prob=None) -> C.Race:
    """A synthetic race: (weight, full ranking) per voter type, one type per party. Each party's shape
    is a 2-D Gaussian at `centers[p]` with standard deviation `spreads[p]` (default 1). Membership
    probabilities default to 0.7 / 0.2 / 0.1 over each type's top three."""
    w = np.array([b[0] for b in ballots], dtype=float)
    rank = np.zeros((len(ballots), P), dtype=int)
    for i, (_, r) in enumerate(ballots):
        rank[i, r] = np.arange(P)
    if prob is None:
        prob = np.zeros((len(ballots), P))
        for i, (_, r) in enumerate(ballots):
            prob[i, r[:3]] = [0.7, 0.2, 0.1][:len(r[:3])]
    centers = np.zeros((P, 2)) if centers is None else np.asarray(centers, float)
    sd = np.ones(P) if spreads is None else np.asarray(spreads, float)
    shapes = (centers, np.array([np.eye(2) * s ** 2 for s in sd]))
    return C.Race(C.Voters(rank, np.asarray(prob, float)), w, shapes)


RANK0 = C.Rules("acceptable", "rank", 0)


def test_coalition_shape_pools_its_voters():
    rng = np.random.default_rng(42)
    Z = rng.normal(size=(600, 2)) + np.repeat([[0, 0], [2, 1], [-1, 3]], 200, axis=0)
    first = np.repeat([0, 1, 2], 200)
    w = rng.uniform(0.5, 2, size=600)
    mean, cov = C.party_shapes(Z, first, w, 3)
    rank = np.tile(np.arange(3), (600, 1))
    rank[first == 1] = [1, 0, 2]
    rank[first == 2] = [1, 2, 0]
    race = C.Race(C.Voters(rank, np.zeros((600, 3))), w, (mean, cov))
    m = first != 2
    direct_mean = w[m] @ Z[m] / w[m].sum()
    d = Z[m] - direct_mean
    direct_cov = (d * w[m][:, None]).T @ d / w[m].sum()
    got_mean, got_cov = C.line_shape(race, frozenset([0, 1]))
    assert np.allclose(got_mean, direct_mean) and np.allclose(got_cov, direct_cov)


def test_overlap_counts_spread():
    I = np.eye(2)
    assert abs(C.bhattacharyya(np.zeros(2), I, np.zeros(2), I) - 100) < 1e-9
    near = C.bhattacharyya(np.zeros(2), I, np.array([1.0, 0]), I)
    # Same centers, but one shape far tighter: the overlap drops, though the centers have not moved.
    tight = C.bhattacharyya(np.zeros(2), I, np.array([1.0, 0]), I * 0.05)
    assert tight < near < 100


def test_closest_shapes_merge_until_the_floor():
    # Parties 0-1 and 3-4 sit close; 2 sits near 1; far party 5 overlaps nobody.
    centers = [[0, 0], [0.5, 0], [1.4, 0], [4, 0], [4.5, 0], [-4, 0]]
    ballots = [(20, [0, 1, 2, 5, 3, 4]), (15, [1, 0, 2, 5, 3, 4]), (18, [2, 1, 0, 3, 4, 5]),
               (20, [3, 4, 2, 1, 0, 5]), (22, [4, 3, 2, 1, 0, 5]), (5, [5, 0, 1, 2, 3, 4])]
    race = race_from(ballots, 6, centers)
    steps = []
    lines, ok, _ = C.form(race, RANK0, steps=steps)
    merges = [e[3] for e in steps if e[0] == "merge"]
    assert ok and not C.violations(race, RANK0, lines), lines
    assert len(merges) >= 4, steps
    # A floor between the third and fourth mergers: 2 joins 0-1, the two blocs stay apart, 5 runs alone.
    r = C.Rules("acceptable", "rank", 0, floor=(merges[2] + merges[3]) / 2)
    lines, ok, _ = C.form(race, r)
    assert ok and not C.violations(race, r, lines)
    assert sorted(map(sorted, lines.values())) == [[0, 1, 2], [3, 4], [5]], lines
    # A floor between the second and third: 2 stays out too, though no line has a majority.
    r = C.Rules("acceptable", "rank", 0, floor=(merges[1] + merges[2]) / 2)
    lines, ok, _ = C.form(race, r)
    assert ok and not C.violations(race, r, lines)
    assert sorted(map(sorted, lines.values())) == [[0, 1], [2], [3, 4], [5]], lines


def test_unfollowed_endorser_moves():
    # On a line with 0, party 1's voters rank 2 (the strongest rival) above 0, the nominee, so 1 moves to 2's line.
    race = race_from([(45, [0, 1, 2]), (10, [1, 2, 0]), (48, [2, 1, 0])], 3, [[0, 0], [0.3, 0], [3, 0]])
    for pull in (0, 1):
        r = C.Rules("acceptable", "rank", pull)
        lines = [frozenset([0, 1]), frozenset([2])]
        assert C.ballot_move(race, r, lines, C.nominees(race, r, lines)) == (1, 0, 1)
        # Nor will formation put 1 with 0: their 99 overlap is the highest, but the merger would not hold.
        lines, ok, _ = C.form(race, C.Rules("acceptable", "rank", pull, floor=60))
        assert ok and sorted(map(sorted, lines.values())) == [[0], [1], [2]], lines


def test_failing_endorser_moves_to_strongest_rival():
    # Party 1 ranks its own line's nominee 0 below 2, the strongest rival, so it fails the check. Its voters
    # like small party 3 best, but it moves to 2's line, the rival plurality makes decisive.
    race = race_from([(40, [0, 2, 1, 3]), (10, [1, 3, 2, 0]), (45, [2, 0, 1, 3]), (5, [3, 1, 2, 0])], 4,
                     [[0, 0], [0.3, 0], [3, 0], [-3, 0]])
    for pull in (0, 1):
        r = C.Rules("acceptable", "rank", pull)
        lines = [frozenset([0, 1]), frozenset([2]), frozenset([3])]
        assert C.ballot_move(race, r, lines, C.nominees(race, r, lines)) == (1, 0, 1)


def test_endorser_stays_when_it_would_fail_on_the_rival_line():
    # 0 and 1 merge, then 2 and 3 (nominee 2). Party 1's voters rank 2 > 0 > 3, so on 0's line they fail
    # against 2. Joining 2's line pulls its shape toward 1 and makes 3 the nominee, whom they rank below 0,
    # the new strongest rival. Moving every round never settled; under the move rule 1 stays with 0.
    centers = [[-1, 2], [-2, 3], [2, -2], [-1, -2]]
    race = race_from([(20, [0, 1, 2, 3]), (15, [1, 2, 0, 3]), (20, [2, 3, 1, 0]), (25, [3, 2, 0, 1])], 4,
                     centers, [1.1, 0.9, 1.2, 1.0])
    r = C.Rules("fit", "rank", 1, floor=20)
    lines = [frozenset([0, 1]), frozenset([2, 3])]
    noms = C.nominees(race, r, lines)
    assert [f[1] for f in C.ballot_failures(race, r, lines, noms)] == [1]
    assert C.nominee(race, r, frozenset([1, 2, 3])) == 3
    assert not C.passes_after_move(race, r, lines, 1, 0, 1)
    assert C.ballot_move(race, r, lines, noms) is None
    got, ok, _ = C.form(race, r)
    assert ok and not C.violations(race, r, got), (got, C.violations(race, r, got))
    assert sorted(map(sorted, got.values())) == [[0, 1], [2, 3]], got


def test_lone_flank_candidate_does_not_veto_a_merger():
    # Far-flank party 0 runs alone. Party 1's voters rank 0 second and 2 third, so under a sincere vote they
    # vote for 0's candidate, not 2, once 1 joins 2's line: the check against every nominee on the ballot
    # blocked this merger. Against the strongest rival, 3, all of 1's voters rank 2 higher, so 1 and 2 merge.
    centers = [[-5, 0], [-1, 0], [0, 0], [4, 0]]
    race = race_from([(5, [0, 1, 2, 3]), (20, [1, 0, 2, 3]), (35, [2, 1, 3, 0]), (40, [3, 2, 1, 0])], 4, centers)
    for pull in (0, 1):
        r = C.Rules("fit", "rank", pull, floor=50)
        lines, ok, _ = C.form(race, r)
        assert ok and not C.violations(race, r, lines), lines
        assert sorted(map(sorted, lines.values())) == [[0], [1, 2], [3]], lines
        assert lines[2] == [2, 1], lines
    # The old check's condition holds on this ballot: none of 1's voters vote for 2 sincerely, all vote for 0.
    M = C.matrix(race, RANK0, {0: [0], 2: [2, 1], 3: [3]})
    assert M[1, 2] == 0 and M[1, 0] == 100


def test_nominee_rules():
    # Line 0+1+2: the two wings rank 1 second, so the smallest party is the most acceptable.
    ballots = [(40, [0, 1, 2]), (25, [1, 0, 2]), (35, [2, 1, 0])]
    race = race_from(ballots, 3, [[0, 0], [1, 0], [2, 0]])
    line = frozenset([0, 1, 2])
    acc = C.acceptability(race, line)
    assert abs(acc[1] - 0.625) < 1e-9 and abs(acc[0] - 0.525) < 1e-9, acc
    assert C.nominee(race, C.Rules("acceptable", "rank", 0), line) == 1
    # Shape fit: equal weights would put the line's center on 1; here 0 is larger, pulling the center
    # toward it, but 1 still sits nearest.
    assert C.nominee(race, C.Rules("fit", "rank", 0), line) == 1
    # The line lists its parties in the rule's order: nominee 1 (0.625), then 0 (0.525), then 2.
    assert C.ranked(race, C.Rules("acceptable", "rank", 0), line) == [1, 0, 2]
    # Two parties, each ranking itself first: the larger one is more acceptable.
    assert C.nominee(race, C.Rules("acceptable", "rank", 0), frozenset([0, 2])) == 0


def test_split_vote_and_pull():
    # Party 2 has no nominee; its voters rank 0 then 1, with probabilities 0.6 / 0.3 / 0.1.
    prob = [[0.9, 0.1, 0], [0.1, 0.9, 0], [0.3, 0.1, 0.6]]
    race = race_from([(40, [0, 1, 2]), (40, [1, 0, 2]), (20, [2, 0, 1])], 3, prob=prob)
    lines = {0: [0], 1: [1, 2]}
    assert abs(C.totals(race, C.Rules("size", "rank", 0), lines)[0] - 60) < 1e-6
    assert abs(C.totals(race, C.Rules("size", "split", 0), lines)[0] - 55) < 1e-4   # 20 x 0.3/0.4
    # Pull 50%: half of 2's voters who would not vote 1 (its endorsement) do so anyway.
    assert abs(C.totals(race, C.Rules("size", "rank", 0.5), lines)[1] - 50) < 1e-6
    # Pull 100%: every voter votes their own party's line, whatever the vote model.
    for model in ("rank", "split"):
        assert abs(C.totals(race, C.Rules("size", model, 1), lines)[1] - 60) < 1e-6


def test_violations_catch_each_failure():
    race = race_from([(45, [0, 1, 2]), (10, [1, 2, 0]), (48, [2, 1, 0])], 3, [[0, 0], [0.3, 0], [3, 0]])
    assert any(m.startswith("ballot check") for m in C.violations(race, RANK0, {0: [0, 1], 2: [2]}))
    assert any("partition" in m for m in C.violations(race, RANK0, {0: [0], 2: [2]}))
    assert any("pick" in m for m in C.violations(race, RANK0, {1: [1, 0], 2: [2]}))
    race4 = race_from([(30, [0, 1, 2, 3]), (25, [1, 0, 2, 3]), (25, [2, 3, 1, 0]), (20, [3, 2, 1, 0])], 4,
                      [[0, 0], [0.3, 0], [3, 0], [3.3, 0]])
    assert any("merged" in m for m in C.violations(race4, RANK0, {0: [0], 1: [1], 2: [2], 3: [3]}))


def test_survey_ballots_settle_and_hold():
    """National race and five states, every setting: every race settles and passes `violations`.
    Nationally at the defaults, Conservative and Nationalist share a line that Libertarian is not on,
    and DSA runs its own candidate."""
    sys.path.insert(0, str(HERE.parents[1] / "scripts"))
    import fusion_plurality as FP
    rank, post, t, state = FP.load_ballots()
    prob, Z = FP.load_extras()
    w = FP.stop_weights(post, t, FP.STOP)
    first = np.argmin(rank, axis=1)
    nat = C.party_shapes(Z, first, w, FP.P)
    picks = [np.arange(len(w))] + [np.flatnonzero(state == s) for s in sorted(set(state))[::10]]
    for ix in picks:
        V = C.Voters(rank[ix], prob[ix])
        shp = nat if len(ix) == len(w) else C.party_shapes(Z[ix], V.first, w[ix], FP.P, nat,
                                                           np.bincount(V.first, minlength=FP.P), FP.SHRINK_K)
        race = C.Race(V, w[ix], shp)
        for st in (x for x in FP.settings() if x["scope"] == "state"):
            r = FP.rules_for(st)
            lines, ok, _ = C.form(race, r)
            assert ok, st
            assert not C.violations(race, r, lines), (st, C.violations(race, r, lines))
        if len(ix) == len(w):
            lines, _, _ = C.form(race, FP.rules_for(FP.DEFAULT))
            line_of = {m: n for n, ms in lines.items() for m in ms}
            assert line_of[FP.IDX["CON"]] == line_of[FP.IDX["NAT"]] != line_of[FP.IDX["LP"]], FP.lines_str(lines)
            assert lines.get(FP.IDX["DSA"]) == [FP.IDX["DSA"]], FP.lines_str(lines)


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_")]
    for n, f in tests:
        f()
        print(f"ok  {n}")
    print(f"{len(tests)} passed")
