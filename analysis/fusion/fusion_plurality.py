#!/usr/bin/env python3
"""
Fusion + plurality for the Senate and the presidency, on the same voters and ballots as the
existing IRV / ranked-pairs simulations.

Which parties share a ballot line comes from three gates (analysis/fusion/coalitions.py):
viability (a line's nominee has at least V% of first preferences), senior partner (at least S x
the line's largest member), and followability (at least F% of each endorsing party's own voters
vote for the nominee). Formation iterates until no party wants to switch lines. Every gate setting
is precomputed, with two optional closeness filters: factor-space overlap and bloc agreement on
the Legislation bills.

Inputs
  data/outputs/pure_multi/presidential_ballots.csv   ranked ballots (posterior order; slates fixed, so
                                                     party order is the same for every office)
  data/processed/efa_factor_scores.csv               commonpostweight, inputstate (row-aligned, as the
                                                     pipeline runners read them)
  data/processed/turnout_propensity.csv              per-cluster validated 2024 turnout, joined by caseid
  data/outputs/pure_multi_turnout_l5_top7/senate/senate_stv_buckets.csv   each state's 5 Senate finalists
  viz/src/data/partyFactorEllipses.json alsoIn      optional filter: % of a party's voters who also sit in
                                                     another party's factor space
  viz/src/data/clusterProfiles.json + houseVoteModelTurnoutL5.json   optional filter: bloc agreement on
                                                     the 37 bills (analysis/coalitions/vote_agreement.py)
  viz/public/data/generalDepth.json, viz/src/data/uncertaintyTurnoutL5.json   payload baselines
Outputs
  viz/src/data/fusionPlurality.json, docs/analysis/fusion_plurality.md   (5% turnout stop)
  viz/public/data/fusion/fusionL{0,5,...,30}.json   every setting, one file per turnout stop, lazy-loaded
                                                    by the Senate and Presidency fusion views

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
sys.path.insert(0, str(ROOT / "analysis" / "coalitions"))
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sim_data as S  # noqa: E402
import coalitions as C  # noqa: E402
from party_codes import CLUSTER_TO_PARTY  # noqa: E402
from vote_agreement import agreement  # noqa: E402

SEED = 42
N_BOOT = 200
STOP = "5"                         # the stop the analysis write-up reports
APP_STOPS = ["0", "5", "10", "15", "20", "25", "30"]
DEPTH = "top7"
SENATE_MAJORITY = 52
# Every setting the app offers, in the order the payload's cells are laid out (row-major).
GRID = {
    "rule": ["electability", "size"],
    "V": [0, 5, 10, 15, 20],          # viability, % of first preferences in the race
    "S": [0.25, 0.5, 0.75, 1.0],      # senior partner, nominee's first preferences / line's largest
    "F": [50, 60, 70, 80],            # followability, % of an endorser's voters who vote for the nominee
    "wDSA": [1.0, 0.5, 0.0],          # Normally / Reluctantly / Never
    "wSTY": [1.0, 0.5, 0.0],
    "extra": ["none", "overlap", "record"],
}
DEFAULT = {"rule": "electability", "V": 10, "S": 0.5, "F": 60, "wDSA": 1.0, "wSTY": 1.0, "extra": "none"}
EXTRA_TAU = {"overlap": 20.0, "record": 70.0}  # % of voters in the nominee's factor space; % of bills agreed
# The earlier rule (one pass, strongest first, factor-space overlap cutoff), kept for the comparison.
LEGACY_CUTOFFS = [5, 10, 15, 20, 25, 30, 40]
LEGACY_DEFAULT_CUTOFF = 20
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


def form_lines_greedy(strength, A, wp, tau):
    """The earlier rule, kept only for the old-versus-new comparison in the write-up.
    Lines (coalitions) for one race. Parties are taken strongest first under the nominee rule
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




# ── Races ────────────────────────────────────────────────────────────────────

def make_race(rank: np.ndarray, w: np.ndarray, order: list[int], memo: dict) -> C.Race:
    """One race for the gates. `memo` is shared between the two rules' Race objects, since the
    vote split on a ballot does not depend on the nominee rule."""
    first = np.argmin(rank, axis=1)
    fp = np.bincount(first, weights=w, minlength=P)
    denom = np.where(fp > 0, fp, 1.0)

    def split(mask: int) -> np.ndarray:
        cand = [p for p in range(P) if mask >> p & 1]
        M = np.zeros((P, P))
        np.add.at(M, (first, plurality_votes(rank, cand)), w)
        return M / denom[:, None] * 100

    return C.Race(fp / fp.sum() * 100, order, split, memo)


def closeness_filters() -> dict[str, np.ndarray]:
    """The optional extra filters, endorser row x nominee column, in %."""
    also = S.load(S.src("partyFactorEllipses.json"))["alsoIn"]
    overlap = np.array([[also[p][q] if p != q else 100.0 for q in ORDER] for p in ORDER])
    bills = S.load(S.src("houseVoteModelTurnoutL5.json"))
    prof = {CLUSTER_TO_PARTY[int(c["id"])]: c["variables"] for c in S.load(S.src("clusterProfiles.json"))}
    support = np.array([[prof[q][b["variable"]]["pct"] / 100 for q in ORDER] for b in bills])
    return {"overlap": overlap, "record": agreement(support, "bloc") * 100}


def settings():
    """Every cell of GRID in payload order."""
    for combo in itertools.product(*GRID.values()):
        yield dict(zip(GRID, combo))


def gates_for(st: dict, filters: dict[str, np.ndarray]) -> C.Gates:
    wp = [1.0] * P
    wp[IDX["DSA"]], wp[IDX["STY"]] = st["wDSA"], st["wSTY"]
    x = st["extra"]
    return C.Gates(st["rule"], st["V"], st["S"], st["F"], tuple(wp),
                   None if x == "none" else filters[x], EXTRA_TAU.get(x, 0.0))


def is_default(st: dict, **over) -> bool:
    return all(st[k] == over.get(k, v) for k, v in DEFAULT.items())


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
    filters = closeness_filters()

    # Validation: national head-to-heads against generalDepth.json at top-7 and this stop.
    gen = S.general(DEPTH, stop)
    val = []
    for mu in gen["condorcetMatchups"]:
        a, b = S.party_of(mu["candidateA"]), S.party_of(mu["candidateB"])
        ia, ib = IDX[a], IDX[b]
        va, vb = w[rank[:, ia] < rank[:, ib]].sum(), w[rank[:, ib] < rank[:, ia]].sum()
        val.append({"a": a, "b": b, "payload": mu["aWinsPct"], "here": round(va / (va + vb) * 100, 3)})
    worst = max(abs(v["payload"] - v["here"]) for v in val)
    if worst > 0.01:
        raise SystemExit(f"stop {stop}: head-to-heads do not reproduce generalDepth.json (worst gap {worst:.3f} points)")

    def first_pref(ix):
        return np.bincount(np.argmin(rank[ix], axis=1), weights=w[ix], minlength=P)

    all_ix = np.arange(len(w))
    rules = GRID["rule"]
    nat_fp = first_pref(all_ix)
    nat_order = {r: strength_order(nat_fp, r, rank, w) for r in rules}
    st_order = {s: {r: strength_order(first_pref(ix), r, rank[ix], w[ix]) for r in rules} for s, ix in sidx.items()}
    nat_memo: dict = {}
    nat_race = {r: make_race(rank, w, nat_order[r][0], nat_memo) for r in rules}
    st_race = {}
    for s, ix in sidx.items():
        memo: dict = {}
        st_race[s] = {r: make_race(rank[ix], w[ix], st_order[s][r][0], memo) for r in rules}

    dist_memo: dict = {}

    def senate_dist(s, cand):
        key = (s, tuple(sorted(cand)))
        if key not in dist_memo:
            ix = sidx[s]
            votes = plurality_votes(rank[ix], sorted(cand))
            onehot = np.zeros((len(ix), P))
            onehot[np.arange(len(ix)), votes] = w[ix]
            tallies = boot[s] @ onehot
            wins = Counter(ORDER[k] for k in tallies.argmax(axis=1))
            point = ORDER[int(np.bincount(votes, weights=w[ix], minlength=P).argmax())]
            dist_memo[key] = ({p: n / N_BOOT for p, n in sorted(wins.items(), key=lambda kv: -kv[1])}, point)
        return dist_memo[key]

    # Outcome tables, one row per distinct set of lines: the national race, and each state's race.
    nat_rows: list[dict] = []
    nat_at: dict[str, int] = {}
    st_rows: dict[str, list[dict]] = {s: [] for s in states}
    st_at: dict[str, dict[str, int]] = {s: {} for s in states}

    def national(lines) -> int:
        key = lines_str(lines)
        if key not in nat_at:
            noms = sorted(lines)
            votes = plurality_votes(rank, noms)
            nat = np.bincount(votes, weights=w, minlength=P)
            sw = {}
            for s, ix in sidx.items():
                t = np.bincount(votes[ix], weights=w[ix], minlength=P)
                sw[s] = {"shares": {ORDER[n]: t[n] / t.sum() for n in noms}, "winner": None, "condorcetWinner": None}
            ec = S.allocate_ec(sw, ev, "fptp")
            nat_at[key] = len(nat_rows)
            nat_rows.append({
                "lines": {ORDER[n]: [ORDER[m] for m in ms] for n, ms in lines.items()},
                "pl": key, "plv": line_votes_str(line_votes(rank, w, lines)),
                "pv": {ORDER[n]: round(nat[n] / nat.sum() * 100, 2) for n in noms},
                "popularWinner": ORDER[int(nat.argmax())],
                "pw": [S.plurality_winner(sw[s]["shares"]) for s in states],
                "ec": ec["byParty"], "ew": ec["winner"],
            })
        return nat_at[key]

    def senate(s, lines) -> int:
        key = lines_str(lines)
        if key not in st_at[s]:
            dist, point = senate_dist(s, list(lines))
            ix = sidx[s]
            st_at[s][key] = len(st_rows[s])
            st_rows[s].append({
                "dist": {p: round(v, 3) for p, v in dist.items() if v >= 0.005}, "point": point, "lines": key,
                "lineVotes": line_votes_str(line_votes(rank[ix], w[ix], lines)),
                "seats": delegation(dist, thr),
            })
        return st_at[s][key]

    cells, scenarios = [], []
    for st in settings():
        g = gates_for(st, filters)
        lines, settled, _ = C.form(nat_race[st["rule"]], g)
        bad = C.violations(nat_race[st["rule"]], g, lines)
        unsettled = [] if settled else ["national"]
        row = [national(lines)]
        seats: Counter = Counter()
        splits = 0
        for s in states:
            race = st_race[s][st["rule"]]
            sl, ok, _ = C.form(race, g)
            bad += [f"{s}: {b}" for b in C.violations(race, g, sl)]
            if not ok:
                unsettled.append(s)
            i = senate(s, sl)
            row.append(i)
            dl = st_rows[s][i]["seats"]
            seats.update(dl)
            splits += dl[0] != dl[1]
        if bad:
            raise SystemExit(f"stop {stop} {st}: gates broken\n  " + "\n  ".join(bad[:10]))
        cells.append(row)
        seats_full = {p: seats.get(p, 0) for p in ORDER}
        nr = nat_rows[row[0]]
        scenarios.append({
            **st,
            "president": {"lines": nr["lines"], "popularVote": nr["pv"], "popularWinner": nr["popularWinner"],
                          "ec": nr["ec"], "ecWinner": nr["ew"]},
            "senate": {"seats": seats_full, "majorities": majorities(seats_full, SENATE_MAJORITY),
                       "splitStates": splits},
            "unsettled": unsettled,
        })
    print(f"  stop {stop}: {len(cells)} settings, {len(nat_rows)} national line sets, "
          f"{sum(len(v) for v in st_rows.values())} state line sets")

    legacy = legacy_defaults(rank, w, states, sidx, nat_fp, first_pref, senate_dist, thr, ev) if stop == STOP else None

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
    obs = {"irv": {x["stateFips"]: x["senatorParty"] for x in S.senate("irv", stop)},
           "rankedPairs": {x["stateFips"]: x["senatorParty"] for x in S.senate("cond", stop)}}
    harness_match = {m: sum(base_point[s][m] == obs[m][s] for s in states) for m in obs}
    U = S.uncertainty(stop)["senate"]
    payload_seats = {"irv": S.delegation_seats(U["irv"]["states"]), "rankedPairs": S.delegation_seats(U["cond"]["states"])}

    fins = sorted({IDX[S.party_of(c["code"])] for c in gen["irvRounds"][0]["candidates"]})
    _, nat_cycle = ranked_pairs(pairwise(rank, w, fins), fins)
    st_cycles = sum(ranked_pairs(pairwise(rank[ix], w[ix], fins), fins)[1] for ix in sidx.values())
    pres_base = {
        "finalists": [ORDER[f] for f in fins],
        "irvWinner": S.party_of(gen["irvWinner"]), "rankedPairsWinner": S.party_of(gen["condorcetWinner"]),
        "ecIrv": {S.party_of(k): v for k, v in S.allocate_ec(gen["irvStateWinners"], ev, "irv")["byParty"].items()},
        "ecRankedPairs": {S.party_of(k): v for k, v in S.allocate_ec(gen["irvStateWinners"], ev, "condorcet")["byParty"].items()},
        "cycles": {"national": int(nat_cycle), "states": int(st_cycles)},
    }

    nat_share = {ORDER[p]: round(float(nat_fp[p] / nat_fp.sum() * 100), 2) for p in range(P)}
    return {
        "meta": {
            "depth": DEPTH, "turnoutStop": stop, "seed": SEED, "bootstrapDraws": N_BOOT,
            "splitThresholdPp": thr, "senateMajority": SENATE_MAJORITY, "electors": sum(ev.values()),
            "grid": GRID, "default": DEFAULT, "extraTau": EXTRA_TAU, "maxRounds": C.MAX_ROUNDS,
            "firstPreferences": nat_share,
            "electabilityOrder": [ORDER[p] for p in nat_order["electability"][0]],
            "filters": {k: {p: {q: round(float(M[IDX[p], IDX[q]]), 1) for q in ORDER if q != p} for p in ORDER}
                        for k, M in filters.items()},
        },
        "validation": val,
        "baselines": {
            "senate": {"harness": {m: dict(c) for m, c in base_seats.items()}, "payload": payload_seats,
                       "cycles": base_cycles, "harnessMatchesPayloadStates": harness_match},
            "president": pres_base,
        },
        "legacy": legacy,
        "scenarios": scenarios,
        "summary": summarise(scenarios),
        "_app": {"states": states, "nat": nat_rows, "st": st_rows, "cells": cells},
    }


def legacy_defaults(rank, w, states, sidx, nat_fp, first_pref, senate_dist, thr, ev) -> dict:
    """The earlier rule at its default (most electable, 20% overlap, everyone endorsing), and its
    national lines at every cutoff, for the comparison in the write-up."""
    also = S.load(S.src("partyFactorEllipses.json"))["alsoIn"]
    A = np.array([[also[p][q] if p != q else 0.0 for q in ORDER] for p in ORDER])
    wp = np.ones(P)
    order = strength_order(nat_fp, "electability", rank, w)
    nat_by_cut = {}
    for cut in LEGACY_CUTOFFS:
        lines, _, _ = form_lines_greedy(order, A, wp, cut)
        nat_by_cut[cut] = lines
    lines = nat_by_cut[LEGACY_DEFAULT_CUTOFF]
    votes = plurality_votes(rank, sorted(lines))
    sw = {}
    for s, ix in sidx.items():
        t = np.bincount(votes[ix], weights=w[ix], minlength=P)
        sw[s] = {"shares": {ORDER[n]: t[n] / t.sum() for n in lines}, "winner": None, "condorcetWinner": None}
    ec = S.allocate_ec(sw, ev, "fptp")
    nat = np.bincount(votes, weights=w, minlength=P)
    seats: Counter = Counter()
    for s, ix in sidx.items():
        sl, _, _ = form_lines_greedy(strength_order(first_pref(ix), "electability", rank[ix], w[ix]), A, wp,
                                     LEGACY_DEFAULT_CUTOFF)
        seats.update(delegation(senate_dist(s, list(sl))[0], thr))
    seats_full = {p: seats.get(p, 0) for p in ORDER}
    return {
        "cutoff": LEGACY_DEFAULT_CUTOFF,
        "nationalLinesByCutoff": {str(c): {ORDER[n]: [ORDER[m] for m in ms] for n, ms in l.items()}
                                  for c, l in nat_by_cut.items()},
        "president": {"popularVote": {ORDER[n]: round(nat[n] / nat.sum() * 100, 2) for n in sorted(lines)},
                      "ec": ec["byParty"], "ecWinner": ec["winner"]},
        "senate": {"seats": seats_full, "majorities": majorities(seats_full, SENATE_MAJORITY)},
    }


def write_app(stop: str, payload: dict) -> Path:
    """Lazy payload for the Senate and Presidency fusion views at one turnout stop. `cells` follows
    `axes` row-major: [national row, then one row index per state in `states` order]."""
    a = payload["_app"]
    gen = S.general(DEPTH, stop)["irvStateWinners"]
    app = {
        "stop": stop, "states": a["states"], "abbr": [gen[f]["stateAbbr"] for f in a["states"]],
        "axes": [[k, v] for k, v in GRID.items()], "extraTau": EXTRA_TAU,
        "senateMajority": SENATE_MAJORITY, "bootstrapDraws": N_BOOT,
        "nat": [[r["pl"], r["plv"], r["pv"], r["pw"], r["ec"], r["ew"]] for r in a["nat"]],
        "st": [[[r["dist"], r["point"], r["lines"], r["lineVotes"], r["seats"]] for r in a["st"][s]] for s in a["states"]],
        "cells": a["cells"],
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
        del payload["_app"]
        # The analysis payload keeps every gate setting with everyone endorsing normally; the summary
        # covers the full grid.
        payload["scenarios"] = [c for c in payload["scenarios"] if c["wDSA"] == 1.0 and c["wSTY"] == 1.0]
        OUT_JSON.write_text(json.dumps(payload, separators=(",", ":")) + "\n")
        print(f"wrote {S.rel(OUT_JSON)} ({OUT_JSON.stat().st_size / 1e6:.2f} MB), {len(payload['scenarios'])} scenarios")
        write_md(payload)
        print(f"wrote {S.rel(OUT_MD)}")


# ── Summary and write-up ─────────────────────────────────────────────────────

def _solo(maj: list[str]) -> str:
    return maj[0] if maj and "+" not in maj[0] else "none"


def _shares(cells: list[dict]) -> dict:
    """Per party, % of cells in which it holds a Senate majority alone, wins the popular vote, and wins
    the Electoral College; 'none' where nobody does."""
    n = len(cells)
    sen = Counter(_solo(c["senate"]["majorities"]) for c in cells)
    pv = Counter(c["president"]["popularWinner"] for c in cells)
    ec = Counter(c["president"]["ecWinner"] or "none" for c in cells)
    pct = lambda cnt: {k: round(v / n * 100, 1) for k, v in sorted(cnt.items(), key=lambda kv: (kv[0] == "none", -kv[1]))}  # noqa: E731
    return {"cells": n, "senateMajority": pct(sen), "popularVote": pct(pv), "electoralCollege": pct(ec)}


def summarise(scenarios: list[dict]) -> dict:
    base = lambda c: c["wDSA"] == 1.0 and c["wSTY"] == 1.0 and c["extra"] == "none"  # noqa: E731
    by_rule = {r: _shares([c for c in scenarios if base(c) and c["rule"] == r]) for r in GRID["rule"]}
    by_extra = {x: _shares([c for c in scenarios if c["wDSA"] == 1.0 and c["wSTY"] == 1.0 and c["extra"] == x])
                for x in GRID["extra"]}
    by_will = {f"{p}={v:g}": _shares([c for c in scenarios if c["extra"] == "none" and c[f"w{p}"] == v
                                      and c[f"w{q}"] == 1.0])
               for p, q in (("DSA", "STY"), ("STY", "DSA")) for v in GRID[f"w{p}"]}
    return {"byRule": by_rule, "byExtra": by_extra, "byWillingness": by_will, "all": _shares(scenarios),
            "unsettledRaces": sum(len(c["unsettled"]) for c in scenarios),
            "races": len(scenarios) * 52}


def _join(xs: list[str], conj: str = "and") -> str:
    xs = list(xs)
    if len(xs) <= 2:
        return f" {conj} ".join(xs)
    return ", ".join(xs[:-1]) + f", {conj} " + xs[-1]


def _coalitions(maj: list[str], seats: dict[str, int]) -> str:
    if not maj:
        return "none"
    if "+" not in maj[0]:
        return f"{maj[0]} alone ({seats[maj[0]]})"
    return "; ".join(f"{m.replace('+', ' + ')} ({sum(seats[p] for p in m.split('+'))})" for m in maj)


def _share_cols(x: dict, key: str) -> str:
    return ", ".join(f"{k} {v:g}%" for k, v in x[key].items())


def _lines_text(lines: dict[str, list[str]]) -> str:
    return "; ".join(f"{n}" + (f" ← {', '.join(ms[1:])}" if len(ms) > 1 else "") for n, ms in lines.items())


def _ec(e: dict) -> str:
    return ", ".join(f"{k} {v}" for k, v in sorted(e.items(), key=lambda kv: -kv[1]))


def write_md(d: dict) -> None:
    m, sm, base, lg = d["meta"], d["summary"], d["baselines"], d["legacy"]
    O = list(m["firstPreferences"])
    fp = m["firstPreferences"]
    maj = m["senateMajority"]
    sc = d["scenarios"]
    find = lambda **over: next(c for c in sc if is_default(c, **over))  # noqa: E731
    dflt = find()
    hb, pb = base["senate"]["harness"], base["president"]
    L: list[str] = []
    w = L.append
    w("# Fusion + plurality: Senate and presidency")
    w("")
    w(f"Same voters, ballots and weights as the app's Senate and presidential general (top-7 depth, "
      f"{m['turnoutStop']}% turnout gap). Generated by `analysis/fusion/fusion_plurality.py` with the gates in "
      "`analysis/fusion/coalitions.py`; payload `viz/src/data/fusionPlurality.json`. No external data sources.")
    w("")
    ds, dp = dflt["senate"], dflt["president"]
    w(f"At the defaults (most electable nominee, viability {DEFAULT['V']}%, senior partner {DEFAULT['S']:g}, "
      f"followability {DEFAULT['F']}%), the national ballot carries {len(dp['lines'])} lines: "
      f"{_lines_text(dp['lines'])} (nominee ← endorsing parties). "
      + (f"{dp['ecWinner']} wins the Electoral College with {dp['ec'][dp['ecWinner']]} of {m['electors']} electors"
         if dp["ecWinner"] else "No nominee reaches an Electoral College majority")
      + f"; {dp['popularWinner']} leads the popular vote with {dp['popularVote'][dp['popularWinner']]:.1f}%. "
      f"Senate seats: {', '.join(f'{p} {n}' for p, n in sorted(ds['seats'].items(), key=lambda kv: -kv[1]) if n)}; "
      f"lines clearing {maj} of 102: {_coalitions(ds['majorities'], ds['seats'])}.")
    w("")
    w(f"Races that did not settle within {m['maxRounds']} rounds, across all {sm['races']:,} races in the grid at this "
      f"stop: {sm['unsettledRaces']}.")
    w("")
    # Old versus new.
    w("## Old and new defaults")
    w("")
    w(f"The earlier rule took parties one at a time, strongest first, and had each endorse the existing nominee whose "
      f"factor space its voters overlapped most, once that overlap reached a cutoff ({lg['cutoff']}% by default). "
      "Under the most-electable rule the order comes from head-to-heads over every voter, so a small party few voters "
      f"rank last sits high: Libertarian, with {fp['LP']:g}% of first preferences, ranked above Nationalist, with "
      f"{fp['NAT']:g}% (order {', '.join(m['electabilityOrder'])}).")
    w("")
    lp_cuts = [c for c, l in lg["nationalLinesByCutoff"].items() if "NAT" in l.get("LP", [])]
    w(f"At cutoffs of {_join([f'{c}%' for c in lp_cuts])}, Conservative had already endorsed Solidarity "
      f"({m['filters']['overlap']['CON']['STY']:g}% of Conservative voters sit in Solidarity's factor space) by the time "
      f"Nationalist's turn came, and the nearest nominee left above Nationalist was Libertarian "
      f"({m['filters']['overlap']['NAT']['LP']:g}% of Nationalist voters sit in Libertarian space; "
      f"{m['filters']['overlap']['LP']['NAT']:g}% of Libertarian voters sit in Nationalist space). Nationalist's "
      f"{fp['NAT']:g}% went on a Libertarian nominee's line. Under the new rule Libertarian fails viability "
      f"({fp['LP']:g}% < {DEFAULT['V']}%) and senior partner ({fp['LP']:g}% < {DEFAULT['S']:g} × {fp['NAT']:g}%), "
      "so it cannot head a line Nationalist joins.")
    w("")
    ol = lg["senate"]
    w(_table(["", f"Earlier rule (overlap ≥ {lg['cutoff']}%)", "Three gates (defaults)"], [
        ["National lines", _lines_text(lg["nationalLinesByCutoff"][str(lg["cutoff"])]), _lines_text(dp["lines"])],
        ["Electoral College", _ec(lg["president"]["ec"]), _ec(dp["ec"])],
        ["EC winner", lg["president"]["ecWinner"] or "no majority", dp["ecWinner"] or "no majority"],
        ["Senate seats", ", ".join(f"{p} {n}" for p, n in sorted(ol["seats"].items(), key=lambda kv: -kv[1]) if n),
         ", ".join(f"{p} {n}" for p, n in sorted(ds["seats"].items(), key=lambda kv: -kv[1]) if n)],
        ["Lines clearing 52", _coalitions(ol["majorities"], ol["seats"]), _coalitions(ds["majorities"], ds["seats"])],
    ], "lll"))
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
      f"winners in {hm['irv']} of 51 states (IRV) and {hm['rankedPairs']} of 51 (ranked pairs). Every formed line "
      "is checked against all three gates (`coalitions.violations`); the run stops on any breach.")
    w("")
    # One gate at a time.
    w("## One gate at a time")
    w("")
    w("Each row moves one gate and holds the other two at their defaults, with every party endorsing normally and no "
      "extra filter.")
    w("")
    for rule in GRID["rule"]:
        rows = []
        for gate in ("V", "S", "F"):
            for v in GRID[gate]:
                c = find(rule=rule, **{gate: v})
                se, pr = c["senate"], c["president"]
                label = {"V": f"viability {v}%", "S": f"senior partner {v:g}", "F": f"followability {v}%"}[gate]
                rows.append([label, _lines_text(pr["lines"]), pr["ecWinner"] or "no majority"]
                            + [se["seats"][p] for p in O] + [_coalitions(se["majorities"], se["seats"])])
        w(f"**{'Most electable' if rule == 'electability' else 'Largest party'} nominee**")
        w("")
        w(_table(["Setting", "National lines", "EC winner", *O, "Lines clearing 52"], rows, "lll" + "r" * len(O) + "l"))
        w("")
    w("## Across the viability × senior partner × followability grid")
    w("")
    w(f"{sm['byRule']['electability']['cells']} combinations per rule (5 × 4 × 4), every party endorsing normally, no "
      "extra filter. % of combinations in which each party holds a Senate majority alone, wins the popular vote, and "
      "wins the Electoral College; none = no party does.")
    w("")
    rows = [[{"electability": "Most electable", "size": "Largest party"}[r], _share_cols(x, "senateMajority"),
             _share_cols(x, "popularVote"), _share_cols(x, "electoralCollege")] for r, x in sm["byRule"].items()]
    w(_table(["Rule", "Senate majority alone", "Popular vote", "Electoral College"], rows, "llll"))
    w("")
    w("Extra filters (both rules, every gate combination, every party endorsing normally): the endorser must also have "
      f"{EXTRA_TAU['overlap']:g}% of its voters in the nominee's factor space (overlap), or its majority must vote with "
      f"the nominee's on {EXTRA_TAU['record']:g}% of the 37 Legislation bills (record).")
    w("")
    rows = [[x, _share_cols(v, "senateMajority"), _share_cols(v, "popularVote"), _share_cols(v, "electoralCollege")]
            for x, v in sm["byExtra"].items()]
    w(_table(["Filter", "Senate majority alone", "Popular vote", "Electoral College"], rows, "llll"))
    w("")
    w("Willingness (both rules, every gate combination, no extra filter, the other party endorsing normally). "
      "Reluctantly raises each bar halfway to 100%; never means the party always runs its own nominee.")
    w("")
    rows = [[k.replace("=", " willingness "), _share_cols(v, "senateMajority"), _share_cols(v, "popularVote"),
             _share_cols(v, "electoralCollege")] for k, v in sm["byWillingness"].items()]
    w(_table(["Setting", "Senate majority alone", "Popular vote", "Electoral College"], rows, "llll"))
    w("")
    w("## Against IRV and ranked pairs")
    w("")
    w("Senate baselines use the same respondent resamples and the app's two-per-state rule; the payload columns "
      "are the app's own delegations, built on re-clustering draws.")
    w("")
    dsize = find(rule="size")["senate"]["seats"]
    py = base["senate"]["payload"]
    rows = [[p, hb["irv"].get(p, 0), hb["rankedPairs"].get(p, 0), py["irv"].get(p, 0), py["rankedPairs"].get(p, 0),
             ds["seats"][p], dsize[p]] for p in O]
    w(_table(["Party", "IRV (resample)", "Ranked pairs (resample)", "IRV (payload)", "Ranked pairs (payload)",
              "Plurality, most electable", "Plurality, largest party"], rows, "lrrrrrr"))
    w("")
    cy = base["senate"]["cycles"]
    w(f"Ranked pairs cycles, Senate: {cy['point']} of 51 states on the full sample; "
      f"{cy['resampleShare'] * 100:.1f}% of state resamples.")
    w("")
    w(_table(["Presidency", "Winner", "EC"], [
        ["IRV (5 finalists)", pb["irvWinner"], _ec(pb["ecIrv"])],
        ["Ranked pairs (5 finalists)", pb["rankedPairsWinner"], _ec(pb["ecRankedPairs"])],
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
    w("- A line is a nominee plus the parties endorsing that nominee. A line with endorsers must pass three gates in "
      "its race (statewide for the Senate, national for the presidency): the nominee's party has at least V% of first "
      "preferences (viability); at least S × the first preferences of the line's largest member (senior partner); and "
      "at least F% of each endorsing party's own voters vote for the nominee on a ballot of that nominee against every "
      "party off the line (followability). A party running alone needs none of them.")
    w("- Followability is judged against the parties off the line, not against the other lines as they stand: "
      "judged against standing lines, a race down to two lines makes every further merge look followed, and four "
      "states snowballed into a single line. It counts voters who vote for the nominee, not those who rank the "
      "nominee above the strongest rival only: against one rival, Progressive endorsed Conservative whenever "
      "Nationalist was the strongest rival, and most races cycled.")
    w("- Formation repeats rounds until none changes anything. In each round, parties in the rule's strength order "
      "(first preferences under the largest-party rule, the race's ranked-pairs order under the most-electable rule) "
      "each join the line, among those whose gates would pass, whose nominee most of their voters would vote for; "
      "heading a line counts as best, and with no passing line a party runs alone. A line's head keeps its line. Each "
      "changed line then re-picks its nominee among its members who pass the gates (largest party, or highest in "
      f"the ranked-pairs order), and breaks up if none does. Capped at {m['maxRounds']} rounds.")
    w(f"- Willingness: DSA and Solidarity can each endorse normally, reluctantly (every bar raised halfway to 100%), "
      "or never.")
    w("- Voting: plurality, each voter choosing their highest-ranked nominee on the ballot. A vote counts on the "
      "voter's own party's line when that party endorsed the nominee.")
    w(f"- Senate seats: {m['bootstrapDraws']} respondent resamples per state (seed {m['seed']}, parties held fixed), "
      f"then the app's rule: the resample leader takes both seats unless the runner-up's win share is within "
      f"{m['splitThresholdPp']:g} points (`SPLIT_THRESHOLD_PP`).")
    w("- Coalitions reported are the seat-holding lines that clear the majority, alone or as a smallest set of up to "
      "three; no fixed left / center / right grouping is used.")
    w("- Electoral College: each state's plurality winner takes its electors (`sim_data.allocate_ec`, fptp).")
    w("")
    OUT_MD.write_text("\n".join(L))


def _table(headers, rows, align=None):
    return S.table(headers, rows, align)


if __name__ == "__main__":
    main()
