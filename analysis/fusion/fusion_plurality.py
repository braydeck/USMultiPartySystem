#!/usr/bin/env python3
"""
Fusion + plurality for the Senate and the presidency, on the same voters and ballots as the
existing IRV / ranked-pairs simulations.

Which parties share a ballot line comes from analysis/fusion/coalitions.py: every party starts alone;
the two lines whose factor-space shapes overlap most merge, until no pair overlaps by the floor setting;
an endorsing party passes the ballot check when more than half of its voters rank its line's nominee above
the strongest rival line's nominee (the other line with the most votes), and otherwise moves to that rival's
line if it would pass there (nominees and the new line's strongest rival recomputed), staying put if not. Voters vote their own party's line, which counts for the nominee it endorses (endorsement pull 100%,
the default). The Senate forms coalitions state by
state; the presidency forms them nationally (a nominee is one national candidate) and each state's
plurality decides its electors. Coalitions are formed again in every resample. Settings: overlap floor, nominee
rule, how a voter whose party has no nominee votes when pull is below 100% (top-ranked nominee, or split by
membership probability), and endorsement pull (100% line-following by default; 0, 25 and 50% are sensitivity
stops: the share of an endorsing party's voters who would not vote for its nominee but follow anyway).

Inputs
  data/outputs/pure_multi/presidential_ballots.csv   ranked ballots (hybrid order: own party first, the rest
                                                     by distance, pipeline/hybrid_ballots.py; slates fixed, so
                                                     party order is the same for every office)
  data/processed/efa_factor_scores.csv               commonpostweight, inputstate (row-aligned, as the
                                                     pipeline runners read them)
  data/processed/turnout_propensity.csv              per-cluster validated 2024 turnout, joined by caseid
  data/outputs/pure_multi_turnout_l5_top7/senate/senate_stv_buckets.csv   each state's 5 Senate finalists
  data/processed/typology_cluster_assignments.csv  membership probabilities (split vote), caseid-aligned
  data/processed/efa_factor_scores.csv FS_F1/F2/F4/F5   each voter's four factor scores; a line's shape is
                                                     its voters' weighted mean and covariance, closeness
                                                     the Bhattacharyya overlap of two shapes
  data/raw/2024 CES Base/CCES24_Common_OUTPUT_vv_topost_final.dta   pid3, pid7, CC24_410 (2024 vote), presvote20post
                                                     (2020 vote), joined by caseid: the coalitions against today's parties
  viz/src/data/partyFactorEllipses.json              alsoIn, for the earlier rule's comparison only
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

SEED = 42
N_BOOT = 200
STOP = "5"                         # the stop the analysis write-up reports
APP_STOPS = ["0", "5", "10", "15", "20", "25", "30"]
DEPTH = "top7"
SENATE_MAJORITY = 52
# Every setting the app offers, in the order the payload's cells are laid out (row-major).
GRID = {
    "scope": ["national", "state"],    # Senate coalitions: the national deal in every state, or each state's own
    "floor": [21, 24.5, 28],           # least overlap (0-100) of two lines' factor-space shapes for them to merge
    "rule": ["acceptable", "fit"],     # nominee: best average ballot position among the line's voters, or best shape fit
    "model": ["rank", "split"],        # vote of a voter whose favorite has no nominee: top-ranked, or split
    "pull": [0, 25, 50, 100],          # % of non-following endorser voters who follow the endorsement anyway (100 = line-following)
}
DEFAULT = {"scope": "national", "floor": 21, "rule": "fit", "model": "rank", "pull": 100}
SHRINK_K = 30                       # respondents: state party shapes shrink toward national by this many
FACTOR_COLS = ["FS_F1", "FS_F2", "FS_F4", "FS_F5"]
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


def line_seats(seats: dict[str, int], lines: dict[int, list[int]] | None = None) -> dict[str, int]:
    """Senate seats per ballot line, each line named by its nominee. With national coalitions (`lines`, the
    national lines) a seat counts for the national line of the party that won it, whichever member was that
    state's nominee; with state-by-state coalitions each seat counts for the line whose nominee won it, which
    that nominee's party names."""
    line_of = {ORDER[m]: ORDER[n] for n, ms in (lines or {}).items() for m in ms}
    out: Counter = Counter()
    for p, n in seats.items():
        if n:
            out[line_of.get(p, p)] += n
    return {p: out[p] for p in ORDER if out[p]}


def majorities(seats: dict[str, int], majority: int) -> list[str]:
    """The coalitions that clear the majority, from the lines that actually won seats (`seats` per line,
    from `line_seats`): a single line if one holds a majority, otherwise every minimal set of up to three
    lines (no member is surplus) that together do, smallest and largest first. Lines named by their
    nominee, in left-right order, joined with '+'."""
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




# ── Voters, closeness, settings ──────────────────────────────────────────────

def load_extras() -> tuple[np.ndarray, np.ndarray]:
    """Membership probabilities (N x P) and four-factor scores (N x 4: FS_F1, F2, F4, F5, each
    standardized with commonpostweight), both row-aligned with load_ballots (asserted by caseid)."""
    sys.path.insert(0, str(ROOT / "pipeline"))
    from party_codes import CLUSTER_TO_PARTY
    typ = pd.read_csv(ROOT / "data/processed/typology_cluster_assignments.csv")
    sc = pd.read_csv(ROOT / "data/processed/efa_factor_scores.csv",
                     usecols=["caseid", "commonpostweight", "FS_F1", "FS_F2", "FS_F4", "FS_F5"])
    if not np.allclose(typ["caseid"].values, sc["caseid"].values):
        raise SystemExit("typology_cluster_assignments.csv is not row-aligned with efa_factor_scores.csv")
    prob = np.zeros((len(typ), P))
    for c, party in CLUSTER_TO_PARTY.items():
        if party in IDX:
            prob[:, IDX[party]] = typ[f"prob_cluster_{c}"].values
    X = sc[FACTOR_COLS].to_numpy()
    w0 = sc["commonpostweight"].to_numpy()
    mu = np.average(X, axis=0, weights=w0)
    sd = np.sqrt(np.average((X - mu) ** 2, axis=0, weights=w0))
    return prob, (X - mu) / sd


DTA = ROOT / "data/raw/2024 CES Base/CCES24_Common_OUTPUT_vv_topost_final.dta"
PARTISAN = {
    "pid": ["Democrat", "Independent", "Republican", "Other"],
    "vote24": ["Harris", "Trump", "Other"],
    "vote20": ["Biden", "Trump", "Other"],
}


def load_partisan() -> dict[str, np.ndarray]:
    """Self-identified party (pid3) and reported 2024 and 2020 presidential vote, row-aligned with
    load_ballots by caseid. '' marks no answer (vote: no reported vote for president)."""
    ids = pd.read_csv(ROOT / "data/processed/efa_factor_scores.csv", usecols=["caseid"])["caseid"]
    d = pd.read_stata(DTA, columns=["caseid", "pid3", "CC24_410", "presvote20post"],
                      convert_categoricals=True).set_index("caseid").loc[ids]
    pid = d["pid3"].astype(str).map({"Democrat": "Democrat", "Republican": "Republican",
                                     "Independent": "Independent"}).fillna("Other")
    v24 = d["CC24_410"].astype(str).map({"Kamala Harris": "Harris", "Donald Trump": "Trump", "nan": "",
                                         "Did not vote for President": ""}).fillna("Other")
    v20 = d["presvote20post"].astype(str).map({"Joe Biden": "Biden", "Donald Trump": "Trump", "nan": "",
                                               "Did not vote for President": ""}).fillna("Other")
    return {"pid": pid.to_numpy(), "vote24": v24.to_numpy(), "vote20": v20.to_numpy()}


def settings():
    """Every cell of GRID in payload order."""
    for combo in itertools.product(*GRID.values()):
        yield dict(zip(GRID, combo))


def rules_for(st: dict) -> C.Rules:
    return C.Rules(st["rule"], st["model"], st["pull"] / 100, st["floor"])


def is_default(st: dict, **over) -> bool:
    return all(st[k] == over.get(k, v) for k, v in DEFAULT.items())


def contiguous(lines: dict[int, list[int]]) -> bool:
    """Every line is an unbroken run of the left-right order (bill-vote agreement). A diagnostic only."""
    return all(max(ms) - min(ms) + 1 == len(ms) for ms in lines.values())


def mutual_pairs(A: np.ndarray) -> list[tuple[int, int]]:
    """Pairs of parties that are each other's closest by shape overlap."""
    Sym = A.copy()
    np.fill_diagonal(Sym, -1)
    best = Sym.argmax(axis=1)
    return [(a, int(best[a])) for a in range(P) if a < best[a] and best[best[a]] == a]


def steps_out(steps: list) -> list:
    """Formation events for the app: ["m", line a, line b, overlap] or ["v", party, from line, to line],
    lines as comma-joined party codes."""
    j = lambda L: ",".join(ORDER[p] for p in sorted(L))  # noqa: E731
    return [["m", j(a), j(b), round(x, 1)] if kind == "merge" else ["v", ORDER[a], j(b), j(x)]
            for kind, a, b, x in steps]


def line_votes_from(race: C.Race, M: np.ndarray, lines: dict[int, list[int]]) -> dict[int, dict[int, float]]:
    """% of the race's votes per nominee, split by ballot line: an endorsing party's own voters on its
    line, everyone else on the nominee's own line."""
    out = {}
    for X, ms in lines.items():
        by = {X: 0.0, **{m: 0.0 for m in ms[1:]}}
        for q in race.present:
            v = race.fp[q] * M[q, X] / 100
            by[q if q in ms[1:] else X] += v
        out[X] = by
    return out


# ── Main ─────────────────────────────────────────────────────────────────────

def compute(stop: str, ballots, extras, partisan: dict[str, np.ndarray]) -> dict:
    rank, post, turnout, state = ballots
    prob, Z = extras
    w = stop_weights(post, turnout, stop)
    rng = np.random.default_rng(SEED)
    states = sorted(set(state))
    sidx = {s: np.flatnonzero(state == s) for s in states}
    boot = {s: rng.multinomial(len(ix), np.full(len(ix), 1 / len(ix)), size=N_BOOT) for s, ix in sidx.items()}
    thr = S.split_threshold_pp()
    ev = S.ec_weights()
    first_all = np.argmin(rank, axis=1)
    nat_shp = C.party_shapes(Z, first_all, w, P)
    nat_fp_w = np.bincount(first_all, weights=w, minlength=P)
    nat_A = np.array([[C.bhattacharyya(nat_shp[0][a], nat_shp[1][a], nat_shp[0][b], nat_shp[1][b]) if a != b else 0.0
                       for b in range(P)] for a in range(P)])
    pairs = mutual_pairs(nat_A)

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

    cells_st = list(settings())
    base_st = [dict(zip(list(GRID)[1:], c)) for c in itertools.product(*list(GRID.values())[1:])]
    base_at = lambda st: next(i for i, b in enumerate(base_st) if all(st[k] == v for k, v in b.items()))  # noqa: E731
    state_share = {s: w[ix].sum() / w.sum() for s, ix in sidx.items()}
    s_code = np.searchsorted(states, state)  # state index per voter

    # Presidency: one national race decides the coalitions (a nominee is one national candidate);
    # each state's plurality among those nominees decides its electors.
    Vn = C.Voters(rank, prob)
    nat_clos = lambda ww: C.party_shapes(Z, first_all, ww, P)  # noqa: E731

    def voter_votes(race: C.Race, r: C.Rules, lines) -> np.ndarray:
        """Each voter's weighted vote across the nominees (N x P), endorsement pull applied."""
        Sv = race.voters.shares(C.mask_of(lines), r.model) * race.w[:, None]
        if r.pull > 0:
            for X, ms in lines.items():
                for m in ms[1:]:
                    rows = race.voters.first == m
                    moved = Sv[rows].sum(axis=1) * r.pull
                    Sv[rows] *= 1 - r.pull
                    Sv[rows, X] += moved
        return Sv

    groups24 = {"Harris": partisan["vote24"] == "Harris", "Trump": partisan["vote24"] == "Trump"}

    def group_votes(race: C.Race, r: C.Rules, lines) -> dict[str, dict[str, float]]:
        """How 2024 Harris and Trump voters vote in this race: % of each group's votes per nominee."""
        Sv = voter_votes(race, r, lines)
        out = {}
        for g, m in groups24.items():
            t = Sv[m].sum(axis=0)
            out[g] = {ORDER[n]: round(float(t[n] / t.sum() * 100), 1) for n in sorted(lines) if t[n] / t.sum() >= 0.0005}
        return out

    def state_shares(race: C.Race, r: C.Rules, lines) -> np.ndarray:
        """Vote share per state (rows, `states` order) for each party's nominee (columns), as %."""
        Sv = voter_votes(race, r, lines)
        T = np.zeros((len(states), P))
        np.add.at(T, s_code, Sv)
        return T / T.sum(axis=1, keepdims=True) * 100

    nat_race = C.Race(Vn, w, nat_clos(w))
    pres_full = []
    for st in base_st:
        r = rules_for(st)
        ev_steps: list = []
        lines, ok, _ = C.form(nat_race, r, steps=ev_steps)
        bad_n = C.violations(nat_race, r, lines) if ok else []
        if bad_n:
            raise SystemExit(f"stop {stop} national {st}: formation broken\n  " + "\n  ".join(bad_n[:10]))
        M = C.matrix(nat_race, r, lines)
        pres_full.append((lines, ok, C.totals(nat_race, r, lines), line_votes_from(nat_race, M, lines),
                          state_shares(nat_race, r, lines), steps_out(ev_steps), group_votes(nat_race, r, lines)))
    nat_boot = rng.multinomial(len(w), np.full(len(w), 1 / len(w)), size=N_BOOT)
    pres_draws = [Counter() for _ in base_st]
    pres_lines = [[None] * N_BOOT for _ in base_st]
    for b in range(N_BOOT):
        wb = w * nat_boot[b]
        rb = C.Race(Vn, wb, nat_clos(wb))
        for k, st in enumerate(base_st):
            r = rules_for(st)
            lines, _, _ = C.form(rb, r)
            pres_lines[k][b] = lines
            sh = state_shares(rb, r, lines)
            noms = sorted(lines)
            sw = {s: {"shares": {ORDER[n]: sh[i, n] for n in noms}, "winner": None, "condorcetWinner": None}
                  for i, s in enumerate(states)}
            pres_draws[k][S.allocate_ec(sw, ev, "fptp")["winner"] or "none"] += 1
    def in_state(race: C.Race, r: C.Rules, nat_lines) -> dict[int, list[int]]:
        out = {}
        for ms in nat_lines.values():
            L = frozenset(m for m in ms if race.fp[m] > 0)
            if L:
                n = C.nominee(race, r, L)
                out[n] = C.ranked(race, r, L)
        return out

    full: dict[str, list] = {}       # state -> per base cell (lines, settled, totals, line votes, race), own coalitions
    draws: dict[str, list] = {}      # state -> per base cell, per resample: winner
    fullN: dict[str, list] = {}      # the same under the national coalitions
    drawsN: dict[str, list] = {}
    bad: list[str] = []
    support_st = []
    for s in states:
        ix = sidx[s]
        V = C.Voters(rank[ix], prob[ix])
        fs = V.first
        counts = np.bincount(fs, minlength=P)
        clos = lambda ww: C.party_shapes(Z[ix], fs, ww, P, nat_shp, counts, SHRINK_K)  # noqa: E731
        race = C.Race(V, w[ix], clos(w[ix]))
        support_st.append({ORDER[p]: round(float(race.fp[p]), 2) for p in race.present})
        full[s] = []
        for st in base_st:
            r = rules_for(st)
            lines, ok, _ = C.form(race, r)
            if ok:
                bad += [f"{s} {st}: {b}" for b in C.violations(race, r, lines)]
            M = C.matrix(race, r, lines)
            full[s].append((lines, ok, C.totals(race, r, lines), line_votes_from(race, M, lines), race))
        draws[s] = [[] for _ in base_st]
        for b in range(N_BOOT):
            wb = w[ix] * boot[s][b]
            rb = C.Race(V, wb, clos(wb))
            for k, st in enumerate(base_st):
                lines, _, _ = C.form(rb, rules_for(st))
                t = C.totals(rb, rules_for(st), lines)
                win = max(t, key=lambda n: (t[n], -rb.pos[n]))
                draws[s][k].append(ORDER[win])
        # National coalitions: the national lines in this state, each line's nominee picked from this
        # state's parties; resamples apply each national resample's lines to its draw of this state.
        fullN[s] = []
        for k, st in enumerate(base_st):
            r = rules_for(st)
            lines = in_state(race, r, pres_full[k][0])
            M = C.matrix(race, r, lines)
            fullN[s].append((lines, True, C.totals(race, r, lines), line_votes_from(race, M, lines), race))
        drawsN[s] = [[] for _ in base_st]
        for b in range(N_BOOT):
            wb = w[ix] * nat_boot[b][ix]
            rb = C.Race(V, wb, clos(wb))
            for k, st in enumerate(base_st):
                r = rules_for(st)
                lines = in_state(rb, r, pres_lines[k][b])
                t = C.totals(rb, r, lines)
                drawsN[s][k].append(ORDER[max(t, key=lambda n: (t[n], -rb.pos[n]))])
    if bad:
        raise SystemExit(f"stop {stop}: formation broken\n  " + "\n  ".join(bad[:10]))

    nat_rows: list[list] = []
    nat_at: dict[str, int] = {}
    st_rows: dict[str, list] = {s: [] for s in states}
    st_at: dict[str, dict[str, int]] = {s: {} for s in states}
    cells, scenarios = [], []
    for k, st in enumerate(cells_st):
        seats: Counter = Counter()
        splits = 0
        row_idx = []
        kb = base_at(st)
        F_, D_ = (fullN, drawsN) if st["scope"] == "national" else (full, draws)
        plines, pok, ptot, plv_d, psh, psteps, ptv = pres_full[kb]
        noms = sorted(plines)
        pw = [ORDER[max(noms, key=lambda n: psh[i, n])] for i in range(len(states))]
        sw = {s: {"shares": {ORDER[n]: psh[i, n] for n in noms}, "winner": None, "condorcetWinner": None}
              for i, s in enumerate(states)}
        sens = {"contiguous": 0, "threeOrFewer": 0, "pairSplits": Counter()}
        unsettled = []
        structures: Counter = Counter()
        for s in states:
            lines, ok, tot, lv, race = F_[s][kb]
            if not ok:
                unsettled.append(s)
            win = max(tot, key=lambda n: (tot[n], -race.pos[n]))
            wins = Counter(D_[s][kb])
            dist = {p: round(n / N_BOOT, 3) for p, n in sorted(wins.items(), key=lambda kv: -kv[1]) if n / N_BOOT >= 0.005}
            dl = delegation({p: n / N_BOOT for p, n in wins.items()}, thr)
            seats.update(dl)
            splits += dl[0] != dl[1]
            row = [dist, ORDER[win], lines_str(lines), line_votes_str(lv), dl]
            key = json.dumps(row)
            if key not in st_at[s]:
                st_at[s][key] = len(st_rows[s])
                st_rows[s].append(row)
            row_idx.append(st_at[s][key])
            sens["contiguous"] += contiguous(lines)
            sens["threeOrFewer"] += len(lines) <= 3
            if len(lines) <= 3:
                line_of = {m: n for n, ms in lines.items() for m in ms}
                sens["pairSplits"].update(f"{ORDER[a]}-{ORDER[b]}" for a, b in pairs
                                          if a in line_of and b in line_of and line_of[a] != line_of[b])
            structures[lines_str(lines)] += 1
        ec = S.allocate_ec(sw, ev, "fptp")
        ew_dist = {p: round(n / N_BOOT, 3) for p, n in sorted(pres_draws[kb].items(), key=lambda kv: -kv[1])}
        pv_r = {ORDER[n]: round(v, 2) for n, v in sorted(ptot.items(), key=lambda kv: -kv[1])}
        support = {ORDER[n]: round(float(sum(nat_race.fp[m] for m in ms)), 1) for n, ms in plines.items()}
        nat = [lines_str(plines), line_votes_str(plv_d), pv_r, pw, ec["byParty"], ec["winner"], ew_dist, support, psteps, ptv]
        if not pok:
            unsettled.append("national")
        key = json.dumps(nat)
        if key not in nat_at:
            nat_at[key] = len(nat_rows)
            nat_rows.append(nat)
        cells.append([nat_at[key]] + row_idx)
        seats_full = {p: seats.get(p, 0) for p in ORDER}
        by_line = line_seats(seats_full, plines if st["scope"] == "national" else None)
        sens["pairSplits"] = dict(sens["pairSplits"])
        scenarios.append({
            **st,
            "president": {"lines": {ORDER[n]: [ORDER[m] for m in ms] for n, ms in plines.items()}, "steps": psteps,
                          "popularVote": pv_r, "popularWinner": next(iter(pv_r)), "ec": ec["byParty"],
                          "ecWinner": ec["winner"], "ecWinShare": ew_dist},
            "senate": {"seats": seats_full, "lineSeats": by_line, "majorities": majorities(by_line, SENATE_MAJORITY),
                       "splitStates": splits},
            "lines": {"distinct": len(structures), "common": dict(structures.most_common(5))},
            "sensibility": sens,
            "unsettled": unsettled,
        })
    print(f"  stop {stop}: {len(cells)} settings, {len(nat_rows)} national rows, "
          f"{sum(len(v) for v in st_rows.values())} state rows")

    def senate_dist(s, cand):
        ix = sidx[s]
        votes = plurality_votes(rank[ix], sorted(cand))
        onehot = np.zeros((len(ix), P))
        onehot[np.arange(len(ix)), votes] = w[ix]
        wins = Counter(ORDER[k] for k in (boot[s] @ onehot).argmax(axis=1))
        return {p: n / N_BOOT for p, n in wins.items()}, None

    def first_pref(ix):
        return np.bincount(np.argmin(rank[ix], axis=1), weights=w[ix], minlength=P)

    nat_fp = first_pref(np.arange(len(w)))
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
            "grid": GRID, "default": DEFAULT, "maxRounds": C.MAX_ROUNDS, "shrinkK": SHRINK_K,
            "firstPreferences": nat_share,
            "shapeOverlap": {p: {q: round(float(nat_A[IDX[p], IDX[q]]), 1) for q in ORDER if q != p} for p in ORDER},
            "mutualPairs": [f"{ORDER[a]}-{ORDER[b]}" for a, b in pairs],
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
        "_app": {"states": states, "nat": nat_rows, "st": st_rows, "cells": cells, "support": nat_share,
                 "supportSt": support_st,
                 "shapes": {ORDER[p]: {"mean": [round(float(x), 4) for x in nat_shp[0][p]],
                                       "cov": [[round(float(x), 4) for x in row] for row in nat_shp[1][p]]}
                            for p in range(P) if nat_fp_w[p] > 0},
                 "factors": ["F1", "F2", "F4", "F5"],
                 "twoParty": two_party(Z, first_all, w, partisan)},
    }


def two_party(Z: np.ndarray, first: np.ndarray, w: np.ndarray, partisan: dict[str, np.ndarray]) -> dict:
    """Today's parties beside the coalitions: each party's voters by self-identified party and by reported
    2024 and 2020 presidential vote, as weighted % of all voters (so a coalition's makeup is the sum over
    its parties; vote counts only those who reported one), and the factor-space
    shapes of Democratic and Republican identifiers and of Harris and Trump voters, on the same scale
    as the party shapes."""
    makeup = {}
    for p in range(P):
        m = first == p
        if not m.any():
            continue
        row = {}
        for key, cats in PARTISAN.items():
            lab = partisan[key]
            row[key] = {c: round(float(w[m & (lab == c)].sum() / w.sum() * 100), 3) for c in cats}
        makeup[ORDER[p]] = row
    groups = {"Democrats": partisan["pid"] == "Democrat", "Republicans": partisan["pid"] == "Republican",
              "Harris voters": partisan["vote24"] == "Harris", "Trump voters": partisan["vote24"] == "Trump"}
    shapes = {}
    for g, m in groups.items():
        mu = np.average(Z[m], axis=0, weights=w[m])
        d = Z[m] - mu
        cov = (d * w[m][:, None]).T @ d / w[m].sum()
        shapes[g] = {"mean": [round(float(x), 4) for x in mu], "cov": [[round(float(x), 4) for x in r] for r in cov]}
    return {"makeup": makeup, "shapes": shapes}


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
        "senate": {"seats": seats_full, "lineSeats": line_seats(seats_full),
                   "majorities": majorities(line_seats(seats_full), SENATE_MAJORITY)},
    }


def write_app(stop: str, payload: dict) -> Path:
    """Lazy payload for the Senate and Presidency fusion views at one turnout stop. `cells` follows
    `axes` row-major: [national row, then one row index per state in `states` order]."""
    a = payload["_app"]
    gen = S.general(DEPTH, stop)["irvStateWinners"]
    app = {
        "stop": stop, "states": a["states"], "abbr": [gen[f]["stateAbbr"] for f in a["states"]],
        "axes": [[k, v] for k, v in GRID.items()],
        "senateMajority": SENATE_MAJORITY, "bootstrapDraws": N_BOOT,
        "support": a["support"], "supportSt": a["supportSt"],
        "factors": a["factors"], "shapes": a["shapes"], "twoParty": a["twoParty"],
        "nat": a["nat"],
        "st": [a["st"][s] for s in a["states"]],
        "cells": a["cells"],
    }
    APP_DIR.mkdir(parents=True, exist_ok=True)
    out = APP_DIR / f"fusionL{stop}.json"
    out.write_text(json.dumps(app, separators=(",", ":")) + "\n")
    return out


def main() -> None:
    ballots = load_ballots()
    extras = load_extras()
    partisan = load_partisan()
    for stop in APP_STOPS:
        payload = compute(stop, ballots, extras, partisan)
        out = write_app(stop, payload)
        print(f"stop {stop}: wrote {S.rel(out)} ({out.stat().st_size / 1e6:.2f} MB)")
        if stop != STOP:
            continue
        del payload["_app"]
        OUT_JSON.write_text(json.dumps(payload, separators=(",", ":")) + "\n")
        print(f"wrote {S.rel(OUT_JSON)} ({OUT_JSON.stat().st_size / 1e6:.2f} MB), {len(payload['scenarios'])} scenarios")
        write_md(payload)
        print(f"wrote {S.rel(OUT_MD)}")


# ── Summary and write-up ─────────────────────────────────────────────────────

def _solo(maj: list[str]) -> str:
    return maj[0] if maj and "+" not in maj[0] else "none"


def _shares(cells: list[dict]) -> dict:
    """Per party, % of cells in which its line holds a Senate majority alone (the line named by its
    nominee), it wins the popular vote, and it wins the Electoral College; 'none' where nobody does."""
    n = len(cells)
    sen = Counter(_solo(c["senate"]["majorities"]) for c in cells)
    pv = Counter(c["president"]["popularWinner"] for c in cells)
    ec = Counter(c["president"]["ecWinner"] or "none" for c in cells)
    pct = lambda cnt: {k: round(v / n * 100, 1) for k, v in sorted(cnt.items(), key=lambda kv: (kv[0] == "none", -kv[1]))}  # noqa: E731
    return {"cells": n, "senateMajority": pct(sen), "popularVote": pct(pv), "electoralCollege": pct(ec)}


def summarise(scenarios: list[dict]) -> dict:
    by_rule = {r: _shares([c for c in scenarios if c["rule"] == r]) for r in GRID["rule"]}
    sens = {k: sum(c["sensibility"][k] for c in scenarios) for k in ("contiguous", "threeOrFewer")}
    splits: Counter = Counter()
    for c in scenarios:
        splits.update(c["sensibility"]["pairSplits"])
    sens["pairSplits"] = dict(splits)
    return {"byRule": by_rule, "all": _shares(scenarios), "sensibility": sens,
            "unsettledRaces": sum(len(c["unsettled"]) for c in scenarios),
            "races": len(scenarios) * 52}


def _join(xs: list[str], conj: str = "and") -> str:
    xs = list(xs)
    if len(xs) <= 2:
        return f" {conj} ".join(xs)
    return ", ".join(xs[:-1]) + f", {conj} " + xs[-1]


def _coalitions(maj: list[str], seats: dict[str, int]) -> str:
    """Majorities as text, `seats` per line: "STY's line alone (66)" or "STY's line + CON's line (57); ..."."""
    if not maj:
        return "none"
    if "+" not in maj[0]:
        return f"{maj[0]}'s line alone ({seats[maj[0]]})"
    return "; ".join(" + ".join(f"{p}'s line" for p in m.split("+")) + f" ({sum(seats[p] for p in m.split('+'))})"
                     for m in maj)


def _share_cols(x: dict, key: str) -> str:
    return ", ".join(f"{k} {v:g}%" for k, v in x[key].items())


def _lines_text(lines: dict[str, list[str]]) -> str:
    return "; ".join(f"{n}" + (f" ← {', '.join(ms[1:])}" if len(ms) > 1 else "") for n, ms in lines.items())


def _ec(e: dict) -> str:
    return ", ".join(f"{k} {v}" for k, v in sorted(e.items(), key=lambda kv: -kv[1]))


def _setting(c: dict) -> str:
    return (f"{'national' if c['scope'] == 'national' else 'state-by-state'} coalitions, "
            f"overlap floor {c['floor']}, "
            f"{'most acceptable' if c['rule'] == 'acceptable' else 'best fit'} nominee, "
            f"{'top-ranked' if c['model'] == 'rank' else 'split'} vote, pull {c['pull']}%")


def _ewshare(e: dict) -> str:
    return ", ".join(f"{k} {v * 100:.0f}%" for k, v in e.items())


def write_md(d: dict) -> None:
    m, sm, base, lg = d["meta"], d["summary"], d["baselines"], d["legacy"]
    O = list(m["firstPreferences"])
    fp = m["firstPreferences"]
    maj = m["senateMajority"]
    sc = d["scenarios"]
    find = lambda **over: next(c for c in sc if is_default(c, **over))  # noqa: E731
    dflt = find()
    hb, pb = base["senate"]["harness"], base["president"]
    seats_txt = lambda st: ", ".join(f"{p} {n}" for p, n in sorted(st.items(), key=lambda kv: -kv[1]) if n)  # noqa: E731
    L: list[str] = []
    w = L.append
    w("# Fusion + plurality: Senate and presidency")
    w("")
    w(f"Same voters, ballots and weights as the app's Senate and presidential general (top-7 depth, "
      f"{m['turnoutStop']}% turnout gap). Generated by `analysis/fusion/fusion_plurality.py` with coalition "
      "formation in `analysis/fusion/coalitions.py`; payload `viz/src/data/fusionPlurality.json`. No external data "
      "sources.")
    w("")
    ds, dp = dflt["senate"], dflt["president"]
    w("Every party starts on its own ballot line. Each line has a shape in factor space, the mean and covariance of "
      "its voters' four factor scores, recomputed from all its voters whenever a party joins. The two lines whose "
      "shapes overlap most merge, as long as they overlap by at least the floor setting (0 to 100); merging stops "
      "when no pair clears the floor, and the line with the most votes wins. A party no line clears the floor with "
      "runs its own candidate. The floor's three settings (21, 24.5, 28) are the midpoints of the overlap ranges "
      "that give one structure nationally: two blocs (18.3 to 23.7), three blocs (23.8 to 25.2), and the closest pairs "
      "only (25.3 to 31.1). Voters vote their own party's line, which counts for the nominee it endorses. An endorsing "
      "party stays on its line when more than half its voters rank the line's nominee above the nominee of the strongest "
      "rival line (the other line with the most votes); otherwise it moves to that rival's line, if it would pass the check there "
      "once that line's nominee and strongest rival are recomputed, and stays where it is if not. By default the "
      "coalitions form once, nationally, and apply to every race: "
      "each state's Senate race carries the national lines, with each line's nominee picked from that state's "
      "parties, and each state's plurality decides its presidential electors. With state-by-state coalitions, each "
      "Senate race forms its own; the presidency stays national, since a nominee is one national candidate.")
    w("")
    w(f"At the defaults ({_setting(dflt)}), the national ballot carries {len(dp['lines'])} lines: "
      f"{_lines_text(dp['lines'])} (nominee ← endorsing parties). "
      + (f"{dp['ecWinner']} wins the Electoral College with {dp['ec'][dp['ecWinner']]} of {m['electors']} electors"
         if dp["ecWinner"] else "No nominee reaches an Electoral College majority")
      + f" (share of {m['bootstrapDraws']} resamples, coalitions formed again in each: {_ewshare(dp['ecWinShare'])}); "
      f"{dp['popularWinner']} leads the popular vote with {dp['popularVote'][dp['popularWinner']]:.1f}%. "
      f"Senate seats: {seats_txt(ds['seats'])}; lines clearing {maj} of 102: {_coalitions(ds['majorities'], ds['lineSeats'])}.")
    w("")
    w(f"Races that did not settle within {m['maxRounds']} rounds, across all {sm['races']:,} races at this stop: "
      f"{sm['unsettledRaces']}.")
    w("")
    w("## How the coalitions formed")
    w("")
    w("National race at the defaults, in order (overlap of the two shapes, 0 to 100):")
    w("")
    for k, e in enumerate(dp["steps"], 1):
        w(f"{k}. " + (f"{e[1].replace(',', ' + ')} and {e[2].replace(',', ' + ')} merge ({e[3]:g})" if e[0] == "m"
                      else f"{e[1]} moves from {e[2].replace(',', ' + ')} to {e[3].replace(',', ' + ')} (ballot check)"))
    w("")
    w("## Every setting")
    w("")
    w("Overlap floor; nominee rule; how a voter whose party has no nominee votes (top-ranked nominee, or split across nominees by "
      "membership probability), which matters only below 100% pull; endorsement pull (the share of an endorsing party's "
      "voters who would not vote for its nominee but do anyway; 100% is the default, voters following their party's "
      "line, and 0, 25 and 50% are sensitivity stops). EC resample shares re-form the national coalitions in each resample.")
    w("")
    rows = []
    for c in sc:
        se, pr = c["senate"], c["president"]
        rows.append([_setting(c), _lines_text(pr["lines"]), pr["ecWinner"] or "no majority", _ewshare(pr["ecWinShare"]),
                     seats_txt(se["seats"]), _coalitions(se["majorities"], se["lineSeats"])])
    w(_table(["Setting", "National lines", "EC winner", "EC, share of resamples", "Senate seats", "Lines clearing 52"],
             rows, "llllll"))
    w("")
    stt = find(scope="state")
    w("## Senate lines")
    w("")
    w(f"Under national coalitions the lines are the same everywhere; the nominee heading each varies by state "
      f"({dflt['lines']['distinct']} different nominee line-ups). Most common:")
    w("")
    w(_table(["Lines (nominee: endorsers; lines separated by /)", "States"],
             [[k.replace("|", " / ").replace(":", ": "), v] for k, v in dflt["lines"]["common"].items()], "lr"))
    w("")
    w(f"With state-by-state coalitions, {stt['lines']['distinct']} different sets of lines across the 51 races "
      f"(Senate seats {seats_txt(stt['senate']['seats'])}). Most common:")
    w("")
    w(_table(["Lines (nominee: endorsers; lines separated by /)", "States"],
             [[k.replace("|", " / ").replace(":", ": "), v] for k, v in stt["lines"]["common"].items()], "lr"))
    w("")
    sens, ds_ = sm["sensibility"], stt["sensibility"]
    w("## Sensibility checks")
    w("")
    w(f"Mutually closest pairs by national shape overlap: {_join([q.replace('-', ' and ') for q in m['mutualPairs']])}. "
      "In state-by-state Senate races with three lines or fewer, how often each pair ends up on opposite lines: at the defaults "
      + (", ".join(f"{k} {v}" for k, v in ds_["pairSplits"].items()) or "never") + f" of {ds_['threeOrFewer']}; "
      "across every setting " + (", ".join(f"{k} {v}" for k, v in sens["pairSplits"].items()) or "never")
      + f" of {sens['threeOrFewer']:,}.")
    w("")
    w(f"State-by-state Senate lines that are an unbroken run of the bill-vote left-right order ({', '.join(O)}): "
      f"{ds_['contiguous']} of 51 races at the defaults. Formation never reads this order; it is an outside check.")
    w("")
    w("## The earlier rule")
    w("")
    w(f"The first version took parties one at a time, strongest first, and had each endorse the existing nominee whose "
      f"factor space its voters overlapped most, once that overlap reached {lg['cutoff']}%. Libertarian "
      f"({fp['LP']:g}% of first preferences) came before Nationalist ({fp['NAT']:g}%) in the head-to-head order, "
      "Conservative had already endorsed Solidarity, and Nationalist's vote went on a Libertarian nominee's line.")
    w("")
    ol = lg["senate"]
    w(_table(["", f"Earlier rule (overlap ≥ {lg['cutoff']}%)", "Current defaults"], [
        ["National lines", _lines_text(lg["nationalLinesByCutoff"][str(lg["cutoff"])]), _lines_text(dp["lines"])],
        ["Electoral College", _ec(lg["president"]["ec"]), _ec(dp["ec"])],
        ["Senate seats", seats_txt(ol["seats"]), seats_txt(ds["seats"])],
        ["Lines clearing 52", _coalitions(ol["majorities"], ol["lineSeats"]), _coalitions(ds["majorities"], ds["lineSeats"])],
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
      f"winners in {hm['irv']} of 51 states (IRV) and {hm['rankedPairs']} of 51 (ranked pairs). Every full-sample race "
      "is checked independently (`coalitions.violations`): each party on one line, each nominee the rule's pick, no "
      "endorser with half or fewer of its voters ranking its nominee above the strongest rival's, and no two lines left "
      "apart that clear the floor and would hold together; the run stops on any breach.")
    w("")
    w("## Against IRV and ranked pairs")
    w("")
    w("Senate baselines use the same respondent resamples and the app's two-per-state rule; the payload columns "
      "are the app's own delegations, built on re-clustering draws.")
    w("")
    dacc = find(rule="acceptable")["senate"]["seats"]
    dfit = find(rule="fit")["senate"]["seats"]
    py = base["senate"]["payload"]
    rows = [[q, hb["irv"].get(q, 0), hb["rankedPairs"].get(q, 0), py["irv"].get(q, 0), py["rankedPairs"].get(q, 0),
             dacc[q], dfit[q]] for q in O]
    w(_table(["Party", "IRV (resample)", "Ranked pairs (resample)", "IRV (payload)", "Ranked pairs (payload)",
              "Plurality, most acceptable", "Plurality, best fit"], rows, "lrrrrrr"))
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
    w("- Ballots: each voter's party order from `data/outputs/pure_multi/presidential_ballots.csv` (own party "
      "first, the other parties by distance to each party's center, so a voter whose party has no nominee votes "
      "for the nearest party that has one). Weights: post-stratification weight × cluster turnout compressed 5% toward parity, as in "
      "`pipeline/pure_only/turnout_weights.py`.")
    w(f"- Closeness: the Bhattacharyya overlap (0 to 100) of two lines' Gaussian shapes in the four factors, each "
      "shape the weighted mean and covariance of the line's voters, so it counts the centers, the spreads and the "
      "tilts. Computed per state from that state's voters, each party's shape shrunk toward its national shape by "
      f"{m['shrinkK']} respondents; national for the presidency and for national coalitions.")
    w("- Coalitions: every party starts alone. Then, until nothing changes: an endorsing party half or fewer of whose "
      "voters rank its line's nominee above the strongest rival line's nominee (the other line with the most votes "
      "under the vote model at that point) moves, as an endorser, to that rival's line, so a candidate who cannot win "
      "does not count against an endorsement; it moves only if it would pass the check there, with that line's "
      "nominee and strongest rival recomputed after the move, and otherwise stays (a party whose arrival changed the "
      "nominee would otherwise flip between two lines every round); "
      "and the two lines whose shapes overlap most merge, if they overlap by at least the floor and the ballot check "
      f"would not undo the merger. No majority target. Capped at {m['maxRounds']} rounds.")
    w("- Rules tried and dropped: natural partners plus the smallest line joining its closest, with closeness the "
      "share of voters inside each other's 90% shapes (a broad shape holds many voters of a tight party far from its "
      "center); centers alone, ranked by the voter-weighted average move (Libertarian joined Nationalist first) or by "
      "the largest single move (the center joined the right, blocked from the left by DSA's distance); testing each "
      "party against the rest of its merged coalition (a broad coalition overlapped Progressive more than Labor did); "
      "merging until one line's parties were the favorites of a majority of voters (a line could stop at 51% of "
      "voters' favorites while its nominee won 37% of the vote, since an endorsement does not move its party's "
      "voters); merging until a nominee won a majority of votes (DSA's own candidate kept the center-left under 50%, "
      "so the right merged in, eight parties on one line); an overlap floor of 15 (the right and center merge at 18); "
      "a floor of 20 (under the split vote, Conservative moves to the center line, which then overlaps Nationalist by "
      "20.2, so all but DSA share one line); "
      "per-state presidential coalitions (each side's electors split "
      "across nominees, so no one won the Electoral College); a ballot check against every nominee on the ballot, "
      "under which a party left its line when fewer than half its voters would vote for the line's nominee and more "
      "would vote for another (dropped 2026-12-08: a candidate who cannot win vetoed mergers, as 68% of Labor voters "
      "are nearer DSA's lone candidate than Solidarity's).")
    w("- Nominee: the member most acceptable to the line's own voters (favorite party on the line): the best "
      "average ballot position, each voter's ranking of the line's parties scored 1 for first down to 0 for last "
      "(most acceptable), or the member whose shape overlaps the line's shape most (best fit). Dropped: the largest "
      "party (a party the ballot check moved onto another line became its nominee by size) and the head-to-head "
      "winner over all voters. Best fit is the default: average ballot position mostly rewards a line's largest "
      "member, whose own voters rank it first, and at floor 21 it makes Nationalist the right line's nominee, with "
      "Conservative endorsing; under best fit Conservative is the nominee and Nationalist endorses.")
    w("- Voting: plurality. By default every voter votes their own party's line, which counts for the nominee it "
      "endorses; a voter whose party runs its own candidate votes for that candidate. Below 100% pull, a voter whose "
      "favorite party has a nominee votes for it, and an endorsing party's voters vote for the nominee they rank "
      "highest, or, with the split vote, split their vote across the nominees in proportion to their membership "
      "probabilities; pull then moves that share of an endorsing party's non-following voters to its endorsed "
      "nominee. A vote counts on the voter's own party's line when that party endorsed the "
      "nominee.")
    w(f"- Uncertainty: {m['bootstrapDraws']} respondent resamples (seed {m['seed']}, parties held fixed). Each resample "
      "re-estimates the shapes and the head-to-head order and forms the coalitions again: national resamples for the "
      "national coalitions (applied to each state's share of the draw), each state's own resamples for state-by-state "
      f"coalitions. Senate seats follow the app's rule on each state's resample win shares (both seats to the leader "
      f"unless the runner-up is within {m['splitThresholdPp']:g} points, `SPLIT_THRESHOLD_PP`); the presidency reports "
      "the share of national resamples each nominee wins the Electoral College.")
    w("- Coalitions reported are the seat-holding lines that clear the majority, alone or as a smallest set of up to "
      "three, each line named by its nominee. Under national coalitions a seat counts for the national line of the "
      "party that won it; under state-by-state coalitions, for the line whose nominee won it. No fixed left / center / "
      "right grouping is used.")
    w("- Electoral College: each state's plurality winner takes its electors (`sim_data.allocate_ec`, fptp).")
    w("")
    OUT_MD.write_text("\n".join(L))


def _table(headers, rows, align=None):
    return S.table(headers, rows, align)


if __name__ == "__main__":
    main()
