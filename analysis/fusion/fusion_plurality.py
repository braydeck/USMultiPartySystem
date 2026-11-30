#!/usr/bin/env python3
"""
Fusion + plurality for the Senate and the presidency, on the same voters and ballots as the
existing IRV / ranked-pairs simulations.

Inputs
  data/outputs/pure_multi/presidential_ballots.csv   ranked ballots (posterior order; slates fixed, so
                                                     party order is the same for every office)
  data/processed/efa_factor_scores.csv               commonpostweight, inputstate (row-aligned, as the
                                                     pipeline runners read them)
  data/processed/turnout_propensity.csv              per-cluster validated 2024 turnout, joined by caseid
  data/outputs/pure_multi_turnout_l5_top7/senate/senate_stv_buckets.csv   each state's 5 Senate finalists
  viz/src/data/partyFactorEllipses.json alsoIn      closeness: % of a party's voters who also sit in another
                                                     party's factor space (pipeline/build_party_factor_ellipses.py)
  viz/public/data/generalDepth.json, viz/src/data/uncertaintyTurnoutL5.json   payload baselines
Outputs
  viz/src/data/fusionPlurality.json, docs/analysis/fusion_plurality.md   (5% turnout stop)
  viz/public/data/fusion/fusionL{0,5,...,30}.json   per-state detail for every setting, one file per
                                                    turnout stop, lazy-loaded by the Senate and
                                                    Presidency fusion views

Top-7 depth throughout. Seed 42.

    python3 analysis/fusion/fusion_plurality.py
"""
from __future__ import annotations

import itertools
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import sim_data as S  # noqa: E402

SEED = 42
N_BOOT = 200
STOP = "5"                         # the stop the analysis write-up reports
APP_STOPS = ["0", "5", "10", "15", "20", "25", "30"]
APP_W = (0.0, 0.5, 1.0)            # the app offers Never / Reluctantly / Normally
DEPTH = "top7"
CUTOFFS = [5, 10, 15, 20, 25, 30, 40]  # % of a party's voters who must also sit in the ally's space, widest first
W_GRID = [0.0, 0.25, 0.5, 0.75, 1.0]
SWEPT = ("DSA", "STY")
SENATE_MAJORITY = 52
OUT_JSON = S.src("fusionPlurality.json")
OUT_MD = ROOT / "docs" / "analysis" / "fusion_plurality.md"
APP_DIR = S.PUB_DATA / "fusion"


def finalists_csv(stop: str) -> Path:
    suffix = f"_l{stop}" if stop != "0" else ""
    return ROOT / f"data/outputs/pure_multi_turnout{suffix}_top7/senate/senate_stv_buckets.csv"

ORDER = S.parties()
P = len(ORDER)
IDX = {p: i for i, p in enumerate(ORDER)}


# ── Voters ────────────────────────────────────────────────────────────────────

def load_ballots():
    """Party ranks (N×P, 0 = first), post-stratification weights, turnout propensity, states."""
    ballots = pd.read_csv(ROOT / "data/outputs/pure_multi/presidential_ballots.csv", index_col="respondent_id")
    efa = pd.read_csv(ROOT / "data/processed/efa_factor_scores.csv", usecols=["caseid", "commonpostweight", "inputstate"])
    turn = pd.read_csv(ROOT / "data/processed/turnout_propensity.csv")
    if not (len(ballots) == len(efa) == len(turn)):
        raise SystemExit(f"row counts differ: ballots {len(ballots)}, efa {len(efa)}, turnout {len(turn)}")
    if not np.allclose(efa["caseid"].values, turn["caseid"].values):
        raise SystemExit("turnout_propensity.csv is not row-aligned with efa_factor_scores.csv by caseid")
    party_of = lambda code: code.rsplit("_", 1)[0]  # noqa: E731
    rank = np.full((len(ballots), P), P, dtype=np.int8)
    for i, row in enumerate(ballots.values):
        seen = 0
        for code in row:
            j = IDX.get(party_of(code))
            if j is None:
                raise SystemExit(f"ballot code {code} is not a live party")
            if rank[i, j] == P:
                rank[i, j] = seen
                seen += 1
    t = turn["turnout_cluster"].values.astype(float)
    state = efa["inputstate"].astype(int).map(lambda f: f"{f:02d}").values
    return rank, efa["commonpostweight"].values.astype(float), t, state


def stop_weights(post: np.ndarray, t: np.ndarray, stop: str) -> np.ndarray:
    """Post weight × cluster turnout compressed toward parity by the stop (pipeline turnout_weights.py)."""
    lam = int(stop) / 100
    return post * (t + lam * (1 - t))


def line_votes(rank: np.ndarray, w: np.ndarray, lines: dict[int, list[int]]) -> dict[int, dict[int, float]]:
    """Plurality vote per nominee, split by ballot line, as % of all votes. A voter whose first-choice
    party endorses the nominee they vote for is counted on that party's line; everyone else on the
    nominee's own line. Sincere voters' candidate choice does not depend on lines, so this only
    attributes votes, it never moves them."""
    noms = sorted(lines)
    votes = plurality_votes(rank, noms)
    first = np.argmin(rank, axis=1)
    member = np.zeros((P, P), dtype=bool)
    for n, ms in lines.items():
        member[n, ms] = True
    line = np.where(member[votes, first], first, votes)
    tot = w.sum()
    out: dict[int, dict[int, float]] = {}
    for n in noms:
        m = votes == n
        out[n] = {int(l): float(w[m & (line == l)].sum() / tot * 100) for l in [n] + [x for x in lines[n] if x != n]}
    return out


def line_votes_str(lv: dict[int, dict[int, float]]) -> str:
    """'CON=30.1/NAT=12.0;STY=20.0/OAO=3.1' — nominee's own line first, then each endorsing line."""
    return ";".join("/".join(f"{ORDER[l]}={v:.1f}" for l, v in by_line.items())
                    for n, by_line in sorted(lv.items(), key=lambda kv: IDX[ORDER[kv[0]]]))


def lines_str(lines: dict[int, list[int]]) -> str:
    """'CON:NAT,LP|STY:OAO|PRG' — nominee, then the parties endorsing that nominee's line."""
    return "|".join(ORDER[n] + (":" + ",".join(ORDER[m] for m in ms if m != n) if len(ms) > 1 else "")
                    for n, ms in sorted(lines.items(), key=lambda kv: IDX[ORDER[kv[0]]]))


# ── Counting ─────────────────────────────────────────────────────────────────

def plurality_votes(rank: np.ndarray, cand: list[int]) -> np.ndarray:
    """Each voter's highest-ranked party among `cand` (sincere vote)."""
    return np.asarray(cand)[np.argmin(rank[:, cand], axis=1)]


def pairwise(rank, w, cand):
    """m[a][b] = weight ranking a above b."""
    m = np.zeros((P, P))
    for a, b in itertools.permutations(cand, 2):
        m[a, b] = w[rank[:, a] < rank[:, b]].sum()
    return m


def ranked_pairs(m, cand) -> tuple[int, bool]:
    """Ranked-pairs winner over `cand` and whether the majority relation has a cycle (no Condorcet
    winner). Pairs lock in order of winning margin."""
    cw = [a for a in cand if all(m[a, b] > m[b, a] for b in cand if b != a)]
    if cw:
        return cw[0], False
    pairs = sorted(((m[a, b] - m[b, a], a, b) for a, b in itertools.permutations(cand, 2) if m[a, b] > m[b, a]),
                   reverse=True)
    locked: dict[int, set] = {c: set() for c in cand}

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
    beaten = {b for a in cand for b in locked[a]}
    return next(c for c in cand if c not in beaten), True


def irv(rank, w, cand) -> int:
    active = list(cand)
    while len(active) > 1:
        tally = np.bincount(plurality_votes(rank, active), weights=w, minlength=P)
        active.remove(min(active, key=lambda c: tally[c]))
    return active[0]


# ── Coalition formation ──────────────────────────────────────────────────────

def strength_order(first_pref, rule, rank, w) -> tuple[list[int], bool]:
    """Parties strongest first under the nominee rule. Size: most first preferences. Electability:
    the race's ranked-pairs order over all parties on all of its ballots (pairs locked by margin,
    then sources taken in turn). Returns (order, whether the majority relation has a cycle)."""
    if rule == "size":
        return sorted(range(P), key=lambda p: -first_pref[p]), False
    cand = list(range(P))
    m = pairwise(rank, w, cand)
    _, cycle = ranked_pairs(m, cand)
    pairs = sorted(((m[a, b] - m[b, a], a, b) for a, b in itertools.permutations(cand, 2) if m[a, b] > m[b, a]),
                   reverse=True)
    locked: dict[int, set] = {c: set() for c in cand}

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
    order, left = [], set(cand)
    while left:
        beaten = {b for a in left for b in locked[a] if b in left}
        src = min((c for c in left if c not in beaten), key=lambda c: -first_pref[c])
        order.append(src)
        left.remove(src)
    return order, cycle


def form_lines(strength, A, wp, tau):
    """Lines (coalitions) for one race. Parties are taken strongest first under the nominee rule
    (`strength_order`). Each party endorses the existing nominee whose factor space its own voters
    overlap most, if willingness × closeness clears the cutoff, and otherwise runs its own nominee.
    So a party only ever endorses a stronger ally, and each line's nominee is its strongest member:
    the largest party under the size rule, the best head-to-head under the electability rule.
    `strength` is the race's (order, cycle) from strength_order, computed once per race and rule.
    Returns (lines as {nominee: members}, cycles hit, converged)."""
    order, cycle = strength
    ok = lambda p, n: wp[p] * A[p, n] >= tau  # noqa: E731
    lines: dict[int, list[int]] = {}
    for p in order:
        best = max((n for n in lines if ok(p, n)), key=lambda n: A[p, n], default=None)
        if best is None:
            lines[p] = [p]
        else:
            lines[best].append(p)
    return lines, int(cycle), True


# ── Delegations (the app's two-per-state convention) ──────────────────────────

def delegation(dist: dict[str, float], thr: float) -> list[str]:
    ranked = sorted(dist.items(), key=lambda kv: -kv[1])
    if len(ranked) > 1 and (ranked[0][1] - ranked[1][1]) * 100 <= thr + 1e-9:
        return [ranked[0][0], ranked[1][0]]
    return [ranked[0][0]] * 2


def majorities(seats: dict[str, int], majority: int) -> list[str]:
    """The coalitions that clear the majority line, from the lines that actually won seats: a single
    line if one holds a majority, otherwise every minimal set of up to three lines (no member is
    surplus) that together do, smallest and largest first. Members in left-right order, joined with '+'."""
    held = [p for p in ORDER if seats.get(p, 0) > 0]
    out: list[tuple[str, ...]] = []
    for k in range(1, len(held) + 1):
        for combo in itertools.combinations(held, k):
            if sum(seats[p] for p in combo) >= majority and not any(set(c) <= set(combo) for c in out):
                out.append(combo)
        if out and k in (1, 3):
            break  # a single line needs no partners; past three lines the list is noise
    out.sort(key=lambda c: (len(c), -sum(seats[p] for p in c)))
    return ["+".join(c) for c in out]


# ── Main ─────────────────────────────────────────────────────────────────────

def compute(stop: str, ballots) -> dict:
    rank, post, turnout, state = ballots
    w = stop_weights(post, turnout, stop)
    rng = np.random.default_rng(SEED)
    states = sorted(set(state))
    sidx = {s: np.flatnonzero(state == s) for s in states}
    boot = {s: rng.multinomial(len(ix), np.full(len(ix), 1 / len(ix)), size=N_BOOT) for s, ix in sidx.items()}
    thr = S.split_threshold_pp()
    ev = S.ec_weights()

    # Validation: national head-to-heads against generalDepth.json at top-7 and this stop.
    gen = S.general(DEPTH, stop)
    val = []
    for mu in gen["condorcetMatchups"]:
        a, b = S.party_of(mu["candidateA"]), S.party_of(mu["candidateB"])
        ia, ib = IDX[a], IDX[b]
        va, vb = w[rank[:, ia] < rank[:, ib]].sum(), w[rank[:, ib] < rank[:, ia]].sum()
        mine = va / (va + vb) * 100
        val.append({"a": a, "b": b, "payload": mu["aWinsPct"], "here": round(mine, 3)})
    worst = max(abs(v["payload"] - v["here"]) for v in val)
    if worst > 0.01:
        raise SystemExit(f"stop {stop}: head-to-heads do not reproduce generalDepth.json (worst gap {worst:.3f} points)")

    # Closeness, oriented A[p, q] = % of p's voters who also sit in q's factor space. A party endorses
    # an ally when willingness × closeness clears the cutoff.
    also = S.load(S.src("partyFactorEllipses.json"))["alsoIn"]
    inputs = {"overlap": np.array([[also[p][q] if p != q else 0.0 for q in ORDER] for p in ORDER])}
    taus = {"overlap": [float(c) for c in CUTOFFS]}

    # First preferences per race.
    def first_pref(ix):
        return np.bincount(np.argmin(rank[ix], axis=1), weights=w[ix], minlength=P)
    nat_fp = first_pref(np.arange(len(w)))
    st_fp = {s: first_pref(ix) for s, ix in sidx.items()}
    rules = ("size", "electability")
    nat_order = {r: strength_order(nat_fp, r, rank, w) for r in rules}
    st_order = {s: {r: strength_order(st_fp[s], r, rank[ix], w[ix]) for r in rules} for s, ix in sidx.items()}

    memo: dict = {}
    lv_memo: dict = {}

    def state_line_votes(s, sl):
        key = (s, lines_str(sl))
        if key not in lv_memo:
            lv_memo[key] = line_votes_str(line_votes(rank[sidx[s]], w[sidx[s]], sl))
        return lv_memo[key]

    def senate_dist(s, cand):
        key = (s, tuple(sorted(cand)))
        if key not in memo:
            ix = sidx[s]
            votes = plurality_votes(rank[ix], sorted(cand))
            onehot = np.zeros((len(ix), P))
            onehot[np.arange(len(ix)), votes] = w[ix]
            tallies = boot[s] @ onehot
            wins = Counter(ORDER[k] for k in tallies.argmax(axis=1))
            point = ORDER[int(np.bincount(votes, weights=w[ix], minlength=P).argmax())]
            memo[key] = ({p: n / N_BOOT for p, n in sorted(wins.items(), key=lambda kv: -kv[1])}, point)
        return memo[key]

    scenarios = []
    for name, A in inputs.items():
        for rule in ("size", "electability"):
            for ti, tau in enumerate(taus[name]):
                for wd, ws in itertools.product(W_GRID, W_GRID):
                    wp = np.ones(P)
                    wp[IDX["DSA"]], wp[IDX["STY"]] = wd, ws
                    # Presidency: one national race.
                    lines, cyc_p, conv_p = form_lines(nat_order[rule], A, wp, tau)
                    noms = sorted(lines)
                    votes = plurality_votes(rank, noms)
                    nat = np.bincount(votes, weights=w, minlength=P)
                    pv = {ORDER[n]: round(nat[n] / nat.sum() * 100, 2) for n in noms}
                    sw = {}
                    for s, ix in sidx.items():
                        t = np.bincount(votes[ix], weights=w[ix], minlength=P)
                        sw[s] = {"shares": {ORDER[n]: t[n] / t.sum() for n in noms}, "winner": None, "condorcetWinner": None}
                    state_winner = [S.plurality_winner(sw[s]["shares"]) for s in states]
                    ec = S.allocate_ec(sw, ev, "fptp")
                    # Senate: one race per state.
                    seats: Counter = Counter()
                    cyc_s, nonconv, splits, st_lines, st_app = 0, 0, 0, {}, []
                    for s in states:
                        sl, c, conv = form_lines(st_order[s][rule], A, wp, tau)
                        cyc_s += c
                        nonconv += not conv
                        dist, point = senate_dist(s, list(sl))
                        st_app.append([{p: round(v, 3) for p, v in dist.items() if v >= 0.005}, point, lines_str(sl),
                                       state_line_votes(s, sl)])
                        dl = delegation(dist, thr)
                        splits += dl[0] != dl[1]
                        seats.update(dl)
                        st_lines[s] = {ORDER[n]: [ORDER[m] for m in ms] for n, ms in sl.items()}
                    seats_full = {p: seats.get(p, 0) for p in ORDER}
                    scen = {
                        "input": name, "rule": rule, "tauLevel": ti, "tau": round(tau, 2),
                        "w": {"DSA": wd, "STY": ws},
                        "president": {
                            "lines": {ORDER[n]: [ORDER[m] for m in ms] for n, ms in lines.items()},
                            "popularVote": pv, "popularWinner": ORDER[int(nat.argmax())],
                            "ec": ec["byParty"], "ecWinner": ec["winner"],
                            "electabilityCycles": cyc_p, "converged": conv_p,
                        },
                        "senate": {
                            "seats": seats_full,
                            "majorities": majorities(seats_full, SENATE_MAJORITY), "splitStates": splits,
                            "electabilityCycles": cyc_s, "nonConverged": nonconv,
                        },
                    }
                    if wd == 1.0 and ws == 1.0:
                        scen["senate"]["lines"] = st_lines
                    scen["app"] = {
                        "seats": {p: n for p, n in seats_full.items() if n},
                        "maj": majorities(seats_full, SENATE_MAJORITY), "st": st_app,
                        "pl": lines_str(lines), "pv": pv, "pw": state_winner,
                        "plv": line_votes_str(line_votes(rank, w, lines)),
                        "ec": ec["byParty"], "ew": ec["winner"],
                    }
                    scenarios.append(scen)
        print(f"  stop {stop} {name}: done")

    # Baselines on the same voters and resamples: party-level IRV and ranked pairs over each state's
    # five Senate finalists, then the national general over the five presidential finalists.
    fin = pd.read_csv(finalists_csv(stop), dtype={"state_fips": int})
    fin_by_state = {f"{f:02d}": sorted({IDX[p] for p in g["finalist_party"]}) for f, g in fin.groupby("state_fips")}
    if set(fin_by_state) != set(states):
        raise SystemExit("Senate finalist states do not match respondent states")
    base_seats = {"irv": Counter(), "rankedPairs": Counter()}
    base_cycles = {"point": 0, "resampleShare": 0.0}
    base_point = {}
    for s in states:
        ix, cand = sidx[s], fin_by_state[s]
        r, ww = rank[ix], w[ix]
        win_irv, win_rp = Counter(), Counter()
        cyc = 0
        for b in range(N_BOOT):
            wb = ww * boot[s][b]
            win_irv[ORDER[irv(r, wb, cand)]] += 1
            wr, c = ranked_pairs(pairwise(r, wb, cand), cand)
            win_rp[ORDER[wr]] += 1
            cyc += c
        base_cycles["resampleShare"] += cyc / N_BOOT / len(states)
        rp_pt, c_pt = ranked_pairs(pairwise(r, ww, cand), cand)
        base_cycles["point"] += c_pt
        base_point[s] = {"irv": ORDER[irv(r, ww, cand)], "rankedPairs": ORDER[rp_pt]}
        for meth, wins in (("irv", win_irv), ("rankedPairs", win_rp)):
            base_seats[meth].update(delegation({p: n / N_BOOT for p, n in wins.items()}, thr))
    # The payload's observed state winners, for a harness check.
    obs = {"irv": {x["stateFips"]: x["senatorParty"] for x in S.senate("irv", stop)},
           "rankedPairs": {x["stateFips"]: x["senatorParty"] for x in S.senate("cond", stop)}}
    harness_match = {m: sum(base_point[s][m] == obs[m][s] for s in states) for m in obs}
    U = S.uncertainty(stop)["senate"]
    payload_seats = {"irv": S.delegation_seats(U["irv"]["states"]), "rankedPairs": S.delegation_seats(U["cond"]["states"])}

    # Presidential baselines from the payload, with a cycle count over the five finalists.
    fins = sorted({IDX[S.party_of(c["code"])] for c in gen["irvRounds"][0]["candidates"]})
    nat_m = pairwise(rank, w, fins)
    _, nat_cycle = ranked_pairs(nat_m, fins)
    st_cycles = sum(ranked_pairs(pairwise(rank[ix], w[ix], fins), fins)[1] for ix in sidx.values())
    pres_base = {
        "finalists": [ORDER[f] for f in fins],
        "irvWinner": S.party_of(gen["irvWinner"]), "rankedPairsWinner": S.party_of(gen["condorcetWinner"]),
        "ecIrv": {S.party_of(k): v for k, v in S.allocate_ec(gen["irvStateWinners"], ev, "irv")["byParty"].items()},
        "ecRankedPairs": {S.party_of(k): v for k, v in S.allocate_ec(gen["irvStateWinners"], ev, "condorcet")["byParty"].items()},
        "cycles": {"national": int(nat_cycle), "states": int(st_cycles)},
    }

    payload = {
        "meta": {
            "depth": DEPTH, "turnoutStop": stop, "seed": SEED, "bootstrapDraws": N_BOOT,
            "splitThresholdPp": thr, "senateMajority": SENATE_MAJORITY, "electors": sum(ev.values()),
            "wGrid": W_GRID, "swept": list(SWEPT),
            "taus": {k: [round(t, 2) for t in v] for k, v in taus.items()},
            "affinity": {k: {p: {q: round(float(M[IDX[p], IDX[q]]), 2) for q in ORDER if q != p} for p in ORDER}
                         for k, M in inputs.items()},
        },
        "validation": val,
        "baselines": {
            "senate": {"harness": {m: dict(c) for m, c in base_seats.items()}, "payload": payload_seats,
                       "cycles": base_cycles, "harnessMatchesPayloadStates": harness_match},
            "president": pres_base,
        },
        "scenarios": scenarios,
        "states": states,
    }
    payload["summary"] = summarise(scenarios)
    return payload


def cell_key(c: dict) -> str:
    """Matches the app's lookup: input|rule|tauLevel|wDSA|wSTY, willingness as JS prints it."""
    return f"{c['input']}|{c['rule']}|{c['tauLevel']}|{c['w']['DSA']:g}|{c['w']['STY']:g}"


def write_app(stop: str, payload: dict) -> Path:
    """Lazy payload for the Senate and Presidency fusion views at one turnout stop."""
    m = payload["meta"]
    app = {
        "stop": stop, "states": payload["states"],
        "abbr": [S.general(DEPTH, stop)["irvStateWinners"][f]["stateAbbr"] for f in payload["states"]],
        "taus": m["taus"], "wGrid": list(APP_W),
        "senateMajority": m["senateMajority"], "bootstrapDraws": m["bootstrapDraws"],
        "cells": {cell_key(c): c["app"] for c in payload["scenarios"]
                  if c["w"]["DSA"] in APP_W and c["w"]["STY"] in APP_W},
    }
    APP_DIR.mkdir(parents=True, exist_ok=True)
    out = APP_DIR / f"fusionL{stop}.json"
    out.write_text(json.dumps(app, separators=(",", ":")) + "\n")
    return out


def main() -> None:
    ballots = load_ballots()
    for stop in APP_STOPS:
        payload = compute(stop, ballots)
        out = write_app(stop, payload)
        print(f"stop {stop}: wrote {S.rel(out)} ({out.stat().st_size / 1e6:.2f} MB)")
        if stop != STOP:
            continue
        for c in payload["scenarios"]:
            del c["app"]
        del payload["states"]
        OUT_JSON.write_text(json.dumps(payload, separators=(",", ":")) + "\n")
        print(f"wrote {S.rel(OUT_JSON)} ({OUT_JSON.stat().st_size / 1e6:.2f} MB), {len(payload['scenarios'])} scenarios")
        write_md(payload)
        print(f"wrote {S.rel(OUT_MD)}")


def _shares(cells: list[dict]) -> dict:
    """Per party, % of cells in which it holds a Senate majority alone, wins the popular vote, and wins
    the Electoral College; 'none' where nobody does."""
    n = len(cells)
    sen = Counter(c["senate"]["majorities"][0] if c["senate"]["majorities"] and "+" not in c["senate"]["majorities"][0]
                  else "none" for c in cells)
    pv = Counter(c["president"]["popularWinner"] for c in cells)
    ec = Counter(c["president"]["ecWinner"] or "none" for c in cells)
    pct = lambda cnt: {k: round(v / n * 100, 1) for k, v in sorted(cnt.items(), key=lambda kv: (kv[0] == "none", -kv[1]))}  # noqa: E731
    return {"cells": n, "senateMajority": pct(sen), "popularVote": pct(pv), "electoralCollege": pct(ec)}


def summarise(scenarios: list[dict]) -> dict:
    by_ir = {f"{i}|{r}": _shares([c for c in scenarios if c["input"] == i and c["rule"] == r])
             for i in ("overlap",) for r in ("size", "electability")}
    sweeps = {p: {str(v): _shares([c for c in scenarios if c["w"][p] == v and c["w"][q] == 1.0])
                  for v in W_GRID}
              for p, q in (("DSA", "STY"), ("STY", "DSA"))}
    return {"byInputRule": by_ir, "all": _shares(scenarios), "sweeps": sweeps,
            "electabilityCycles": sum(c["senate"]["electabilityCycles"] + c["president"]["electabilityCycles"]
                                      for c in scenarios),
            "nonConverged": sum(c["senate"]["nonConverged"] + (not c["president"]["converged"]) for c in scenarios)}


def _join(xs: list[str], conj: str = "and") -> str:
    xs = list(xs)
    if len(xs) <= 2:
        return f" {conj} ".join(xs)
    return ", ".join(xs[:-1]) + f", {conj} " + xs[-1]


def _pct(x: float) -> str:
    return f"{x:g}%"


def _table(headers, rows, align=None):
    return S.table(headers, rows, align)


def _coalitions(maj: list[str], seats: dict[str, int]) -> str:
    if not maj:
        return "none"
    if "+" not in maj[0]:
        return f"{maj[0]} alone ({seats[maj[0]]})"
    return "; ".join(f"{m.replace('+', ' + ')} ({sum(seats[p] for p in m.split('+'))})" for m in maj)


def _share_cols(x: dict, key: str) -> str:
    return ", ".join(f"{k} {v:g}%" for k, v in x[key].items())


def write_md(d: dict) -> None:
    m, sm, base = d["meta"], d["summary"], d["baselines"]
    sc = [c for c in d["scenarios"] if c["w"] == {"DSA": 1.0, "STY": 1.0}]
    by_rule = {r: [c for c in sc if c["rule"] == r] for r in ("electability", "size")}
    O = list(m["affinity"]["overlap"].keys())
    hb, pb = base["senate"]["harness"], base["president"]
    maj = m["senateMajority"]
    single = Counter(c["senate"]["majorities"][0] for c in sc
                     if c["senate"]["majorities"] and "+" not in c["senate"]["majorities"][0])
    n_single = sum(single.values())
    cut_where = lambda cs, f: [f"{c['tau']:g}%" for c in cs if f(c)]  # noqa: E731
    el = by_rule["electability"]
    con_sty = cut_where(el, lambda c: "CON" in c["president"]["lines"].get("STY", []))
    nat_con = cut_where(el, lambda c: "NAT" in c["president"]["lines"].get("CON", []))
    L: list[str] = []
    w = L.append
    w("# Fusion + plurality: Senate and presidency")
    w("")
    w(f"Same voters, ballots and weights as the app's Senate and presidential general (top-7 depth, "
      f"{m['turnoutStop']}% turnout gap). Generated by `analysis/fusion/fusion_plurality.py`; payload "
      "`viz/src/data/fusionPlurality.json`. No external data sources.")
    w("")
    w(f"With every party endorsing normally, one line holds a Senate majority ({maj} of 102) alone in {n_single} of "
      f"{len(sc)} runs (2 nominee rules × 7 overlap cutoffs)"
      + (": " + _join([f"{p} in {n}" for p, n in single.most_common()]) if single else "")
      + f". In the other {len(sc) - n_single}, no line reaches {maj} and it takes two or more to clear it. "
      f"Across the full grid ({sm['all']['cells']} cells, DSA and Solidarity willingness each 0 to 1), a single line "
      f"holds a Senate majority in {100 - sm['all']['senateMajority'].get('none', 0):g}% of cells "
      f"({_share_cols(sm['all'], 'senateMajority')}).")
    w("")
    w(f"Under the most-electable rule, Conservative endorses Solidarity for president at overlap cutoffs of "
      f"{_join(con_sty) if con_sty else 'none'}, because {m['affinity']['overlap']['CON']['STY']:g}% of Conservative "
      f"voters sit in Solidarity's factor space. Nationalist endorses Conservative at "
      f"{_join(nat_con) if nat_con else 'none'} ({m['affinity']['overlap']['NAT']['CON']:g}% of Nationalist voters "
      f"sit in Conservative space; {m['affinity']['overlap']['CON']['NAT']:g}% of Conservative voters sit in "
      "Nationalist space).")
    w("")
    irv_s = ", ".join(f"{p} {n}" for p, n in sorted(hb["irv"].items(), key=lambda kv: -kv[1]))
    rp_s = ", ".join(f"{p} {n}" for p, n in sorted(hb["rankedPairs"].items(), key=lambda kv: -kv[1]))
    w(f"On the same resamples, IRV seats {irv_s} and ranked pairs seats {rp_s}. Both elect {pb['irvWinner']} president.")
    w("")
    w("## Validation")
    w("")
    w("National head-to-heads on these ballots against `viz/public/data/generalDepth.json` (top7, 5%):")
    w("")
    w(_table(["Matchup", "Payload % row party", "Here"],
             [[f"{v['a']} vs {v['b']}", f"{v['payload']:.1f}", f"{v['here']:.1f}"] for v in d["validation"]], "lrr"))
    w("")
    hm = base["senate"]["harnessMatchesPayloadStates"]
    w(f"Party-level IRV and ranked pairs over each state's five Senate finalists reproduce the payload's state "
      f"winners in {hm['irv']} of 51 states (IRV) and {hm['rankedPairs']} of 51 (ranked pairs).")
    w("")
    w("## Senate seats with every party endorsing normally")
    w("")
    w(f"102 seats, {maj} to win. Cutoff: the share of a party's voters who must also sit in an ally's factor "
      "space before the party endorses that ally. Coalitions lists the line that holds a majority alone, or "
      "every smallest set of lines that does together, with their seats.")
    w("")
    rows = []
    for c in sc:
        se = c["senate"]
        rows.append([c["rule"], f"{c['tau']:g}%"] + [se["seats"][p] for p in O]
                    + [_coalitions(se["majorities"], se["seats"]), se["splitStates"], se["electabilityCycles"]])
    w(_table(["Rule", "Cutoff", *O, "Coalitions", "Split states", "Cycles"], rows, "lr" + "r" * len(O) + "lrr"))
    w("")
    w("## Presidency with every party endorsing normally")
    w("")
    w(f"National lines (nominee: endorsing parties), plurality popular vote, and the Electoral College under "
      f"current law (statewide winner-take-all, {m['electors']} electors, port of `ecAllocation.ts`). "
      "No EC majority sends the race to a House contingent election.")
    w("")
    rows = []
    for c in sc:
        pr = c["president"]
        lines = "; ".join(f"{n}: {', '.join(x for x in ms if x != n) or '—'}" for n, ms in pr["lines"].items())
        pvw = pr["popularWinner"]
        ec = ", ".join(f"{k} {v}" for k, v in sorted(pr["ec"].items(), key=lambda kv: -kv[1]))
        rows.append([c["rule"], f"{c['tau']:g}%", lines, f"{pvw} {pr['popularVote'][pvw]:.1f}%", ec,
                     pr["ecWinner"] or "no majority", pr["electabilityCycles"]])
    w(_table(["Rule", "Cutoff", "Lines", "Popular winner", "EC", "EC winner", "Cycles"], rows, "lrllllr"))
    w("")
    w("## Across the cutoff × willingness grid")
    w("")
    w(f"Each rule covers 7 cutoffs × {len(m['wGrid'])} DSA × {len(m['wGrid'])} Solidarity willingness levels = "
      f"{sm['byInputRule']['overlap|size']['cells']} cells. % of cells in which each party holds a Senate majority "
      "alone, wins the popular vote, and wins the Electoral College; none = no party does.")
    w("")
    rows = []
    for k, x in [*sm["byInputRule"].items(), ("overlap|both rules", sm["all"])]:
        rows.append([k.split("|")[1], _share_cols(x, "senateMajority"), _share_cols(x, "popularVote"),
                     _share_cols(x, "electoralCollege")])
    w(_table(["Rule", "Senate majority alone", "Popular vote", "Electoral College"], rows, "llll"))
    w("")
    w("Willingness sweeps, each with the other party endorsing normally, pooled over rules and cutoffs "
      f"({sm['sweeps']['DSA']['1.0']['cells']} cells per row):")
    w("")
    rows = []
    for p in m["swept"]:
        for v, x in sm["sweeps"][p].items():
            rows.append([f"{p} willingness {float(v):g}", _share_cols(x, "senateMajority"), _share_cols(x, "popularVote"),
                         _share_cols(x, "electoralCollege")])
    w(_table(["Setting", "Senate majority alone", "Popular vote", "Electoral College"], rows, "llll"))
    w("")
    w(f"Races whose majority relation has a cycle when ordering parties by electability, summed across the grid: "
      f"{sm['electabilityCycles']}.")
    w("")
    w("## Against IRV and ranked pairs")
    w("")
    w("Senate baselines use the same respondent resamples and the app's two-per-state rule; the payload columns "
      "are the app's own delegations, built on re-clustering draws. Plurality columns are mean seats over the "
      f"{len(by_rule['size'])} runs of each rule with every party endorsing normally.")
    w("")
    mean = {r: {p: round(sum(c["senate"]["seats"][p] for c in cs) / len(cs), 1) for p in O} for r, cs in by_rule.items()}
    py = base["senate"]["payload"]
    rows = [[p, hb["irv"].get(p, 0), hb["rankedPairs"].get(p, 0), py["irv"].get(p, 0), py["rankedPairs"].get(p, 0),
             mean["electability"][p], mean["size"][p]] for p in O]
    w(_table(["Party", "IRV (resample)", "Ranked pairs (resample)", "IRV (payload)", "Ranked pairs (payload)",
              "Plurality, most electable (mean)", "Plurality, largest party (mean)"], rows, "lrrrrrr"))
    w("")
    cy = base["senate"]["cycles"]
    w(f"Ranked pairs cycles, Senate: {cy['point']} of 51 states on the full sample; "
      f"{cy['resampleShare'] * 100:.1f}% of state resamples.")
    w("")
    ec_fmt = lambda e: ", ".join(f"{k} {v}" for k, v in sorted(e.items(), key=lambda kv: -kv[1]))  # noqa: E731
    w(_table(["Presidency", "Winner", "EC"], [
        ["IRV (5 finalists)", pb["irvWinner"], ec_fmt(pb["ecIrv"])],
        ["Ranked pairs (5 finalists)", pb["rankedPairsWinner"], ec_fmt(pb["ecRankedPairs"])],
    ], "lll"))
    w("")
    w(f"Ranked pairs cycles, presidency: {pb['cycles']['national']} national, {pb['cycles']['states']} of 51 states. "
      f"Finalists: {', '.join(pb['finalists'])}.")
    w("")
    w("## Method")
    w("")
    w("- Ballots: each voter's party order from `data/outputs/pure_multi/presidential_ballots.csv` (posterior "
      "order; slates are fixed, so the order is the same for every office). Weights: post-stratification weight × "
      "cluster turnout compressed 5% toward parity, as in `pipeline/pure_only/turnout_weights.py`.")
    w("- Closeness: the share of a party's voters who also sit in the ally's factor space, meaning inside the "
      "ally's 90% shape on all four factors at once (`alsoIn` in `viz/src/data/partyFactorEllipses.json`, the "
      "numbers the Party Overlap chart shows). It is directional.")
    w("- Coalitions, per race: parties go strongest first (by first preferences under the largest-party rule, by "
      "the race's ranked-pairs order on all ballots under the most-electable rule). Each joins the existing line "
      "whose nominee's space its voters overlap most, if willingness × overlap clears the cutoff; otherwise it "
      "runs its own nominee. So a party only endorses a stronger ally, and each line's nominee is its strongest member.")
    w("- Voting: plurality, each voter choosing their highest-ranked nominee on the ballot. A sincere voter's "
      "choice depends only on which nominees run; the app attributes each vote to the voter's own party's line "
      "when that party endorsed the nominee.")
    w(f"- Senate seats: {m['bootstrapDraws']} respondent resamples per state (seed {m['seed']}, parties held fixed), "
      f"then the app's rule: the resample leader takes both seats unless the runner-up's win share is within "
      f"{m['splitThresholdPp']:g} points (`SPLIT_THRESHOLD_PP`).")
    w("- Coalitions reported are the seat-holding lines that clear the majority, alone or as a smallest set; "
      "no fixed left / center / right grouping is used.")
    w("- Electoral College: each state's plurality winner takes its electors (`sim_data.allocate_ec`, fptp).")
    w("")
    OUT_MD.write_text("\n".join(L))


if __name__ == "__main__":
    main()
