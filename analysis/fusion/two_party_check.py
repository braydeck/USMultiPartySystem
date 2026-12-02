#!/usr/bin/env python3
"""
Do the fusion coalitions rebuild the Democratic and Republican parties?

Compares the national fusion coalitions (the default lines at the 5% turnout stop, and the three-coalition
lines at an overlap floor of 25) with today's parties three ways:
  1. which factor carries the most partisanship (weighted correlation with 7-point party ID and with the
     2024 Trump-Harris vote, and how well each factor alone separates Democrats from Republicans, AUC);
  2. each coalition's makeup by self-identified party (pid3, and pid7 with leaners folded in) and by
     2024 and 2020 presidential vote, and how many of each party's identifiers or voters each coalition holds;
  3. the shape overlap (Bhattacharyya, 0-100, the measure coalitions merge on) between each coalition's
     voters and Democratic / Republican identifiers and Harris / Trump voters.

A voter belongs to the coalition whose line carries their favorite party (first preference).
Weights: commonpostweight (CES's weight for post-election items), not the turnout-stop weights the
coalitions are formed on, so the vote comparison reads against the CES electorate.

Inputs
  data/raw/2024 CES Base/CCES24_Common_OUTPUT_vv_topost_final.dta   pid3, pid7, CC24_410 (2024 vote,
                                                                    post wave), presvote20post; joined by caseid
  analysis/fusion/fusion_plurality.py loaders                       ballots, factor scores, weights
Output
  data/outputs/fusion/two_party_check.json, and a printed summary. Seed 42 (no randomness used).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import coalitions as C  # noqa: E402
import fusion_plurality as F  # noqa: E402

DTA = ROOT / "data/raw/2024 CES Base/CCES24_Common_OUTPUT_vv_topost_final.dta"
OUT = ROOT / "data/outputs/fusion/two_party_check.json"
FACTORS = {"F1": "Security & Order", "F2": "Government Distrust", "F4": "Cultural Conservatism",
           "F5": "Economic Conservatism"}


def wmean(x, w):
    return float(np.average(x, weights=w))


def wcorr(x, y, w):
    mx, my = wmean(x, w), wmean(y, w)
    return float(np.average((x - mx) * (y - my), weights=w)
                 / np.sqrt(np.average((x - mx) ** 2, weights=w) * np.average((y - my) ** 2, weights=w)))


def wauc(score, pos, w):
    """P(a random weighted positive outscores a random weighted negative)."""
    o = np.argsort(score, kind="mergesort")
    s, p, ww = score[o], pos[o], w[o]
    neg_cum = np.cumsum(ww * ~p)
    # ties are negligible on continuous factor scores
    return float((ww[p] * (neg_cum[p])).sum() / (ww[p].sum() * ww[~p].sum()))


def kish(w):
    return float(w.sum() ** 2 / (w ** 2).sum())


def shape(Z, w):
    m = np.average(Z, axis=0, weights=w)
    d = Z - m
    return m, (d * w[:, None]).T @ d / w.sum()


def main():
    rank, post, turnout, _ = F.load_ballots()
    prob, Z = F.load_extras()
    sc = pd.read_csv(ROOT / "data/processed/efa_factor_scores.csv", usecols=["caseid", "commonpostweight"])
    ces = pd.read_stata(DTA, columns=["caseid", "pid3", "pid7", "CC24_410", "presvote20post"],
                        convert_categoricals=True).set_index("caseid").loc[sc.caseid]
    w = sc["commonpostweight"].to_numpy()
    first = np.argmin(rank, axis=1)
    O = F.ORDER

    # Coalitions: national formation at the defaults, and at an overlap floor of 25.
    ws = F.stop_weights(post, turnout, "5")
    race = C.Race(C.Voters(rank, prob), ws, C.party_shapes(Z, first, ws, F.P))
    variants = {}
    for floor in (21, 24.5):
        r = F.rules_for(dict(scope="national", floor=floor, rule="acceptable", model="rank", pull=0))
        lines, ok, _ = C.form(race, r)
        variants[f"floor{floor}"] = {O[n]: [O[m] for m in ms] for n, ms in lines.items()}

    pid3 = ces["pid3"].astype(str).map({"Democrat": "Democrat", "Republican": "Republican",
                                        "Independent": "Independent"}).fillna("Other / not sure").to_numpy()
    p7 = ces["pid7"].astype(str).to_numpy()
    lean = np.where(np.char.find(p7.astype(str), "Democrat") >= 0, "Democrat incl. leaners",
                    np.where(np.char.find(p7.astype(str), "Republican") >= 0, "Republican incl. leaners",
                             np.where(p7 == "Independent", "Pure independent", "Not sure / other")))
    v24 = ces["CC24_410"].astype(str).map({"Kamala Harris": "Harris", "Donald Trump": "Trump", "nan": "No report",
                                           "Did not vote for President": "Did not vote"}).fillna("Other candidate").to_numpy()
    v20 = ces["presvote20post"].astype(str).map({"Joe Biden": "Biden", "Donald Trump": "Trump", "nan": "No report",
                                                 "Did not vote for President": "Did not vote"}).fillna("Other candidate").to_numpy()

    # 1. Partisan valence of each factor.
    pid7_num = ces["pid7"].cat.codes.to_numpy().astype(float) + 1  # 1 strong D .. 7 strong R, 8 not sure
    ok7 = (pid7_num >= 1) & (pid7_num <= 7)
    two24 = np.isin(v24, ["Harris", "Trump"])
    dr = np.isin(pid3, ["Democrat", "Republican"])
    valence = {}
    for k, col in enumerate(F.FACTOR_COLS):
        f = Z[:, k]
        valence[FACTORS[col[3:]]] = {
            "r_pid7": round(wcorr(f[ok7], pid7_num[ok7], w[ok7]), 3),
            "r_trump2024": round(wcorr(f[two24], (v24[two24] == "Trump").astype(float), w[two24]), 3),
            "auc_rep_vs_dem": round(wauc(f[dr], pid3[dr] == "Republican", w[dr]), 3),
        }

    def crosstab(coal_of, labels, cats):
        out = {}
        for c in sorted(set(coal_of)):
            m = coal_of == c
            tot = w[m].sum()
            out[c] = {"share_of_voters": round(w[m].sum() / w.sum() * 100, 1), "n": int(m.sum()),
                      "n_eff": round(kish(w[m])),
                      "makeup": {k: round(w[m & (labels == k)].sum() / tot * 100, 1) for k in cats}}
        held = {k: {c: round(w[(coal_of == c) & (labels == k)].sum() / w[labels == k].sum() * 100, 1)
                    for c in sorted(set(coal_of))} for k in cats}
        return out, held

    result = {"valence": valence, "variants": {}}
    for name, lines in variants.items():
        party_line = {m: n for n, ms in lines.items() for m in ms}
        label = {n: (" + ".join(ms) if len(ms) > 1 else ms[0]) for n, ms in lines.items()}
        coal = np.array([label[party_line[O[p]]] for p in first])
        v = {"lines": lines}
        v["pid3"] = crosstab(coal, pid3, ["Democrat", "Republican", "Independent", "Other / not sure"])
        v["pid7"] = crosstab(coal, lean, ["Democrat incl. leaners", "Republican incl. leaners", "Pure independent", "Not sure / other"])
        # 2024 / 2020 vote among those who reported a vote for president
        for key, lab, cats in (("vote2024", v24, ["Harris", "Trump", "Other candidate"]),
                               ("vote2020", v20, ["Biden", "Trump", "Other candidate"])):
            m = np.isin(lab, cats)
            ww, cc, ll = w[m], coal[m], lab[m]
            out, held = {}, {}
            for c in sorted(set(cc)):
                mm = cc == c
                out[c] = {"n": int(mm.sum()), "makeup": {k: round(ww[mm & (ll == k)].sum() / ww[mm].sum() * 100, 1) for k in cats}}
            for k in cats:
                held[k] = {c: round(ww[(cc == c) & (ll == k)].sum() / ww[ll == k].sum() * 100, 1) for c in sorted(set(cc))}
            v[key] = (out, held)
        # Shape overlap with today's parties and 2024 voters.
        groups = {"Democrats": pid3 == "Democrat", "Republicans": pid3 == "Republican",
                  "Harris voters": v24 == "Harris", "Trump voters": v24 == "Trump"}
        gs = {g: shape(Z[m], w[m]) for g, m in groups.items()}
        v["overlap"] = {c: {g: round(C.bhattacharyya(*shape(Z[coal == c], w[coal == c]), *gs[g]), 1) for g in groups}
                        for c in sorted(set(coal))}
        v["overlap_reference"] = {"Democrats vs Republicans": round(C.bhattacharyya(*gs["Democrats"], *gs["Republicans"]), 1),
                                  "Harris vs Trump voters": round(C.bhattacharyya(*gs["Harris voters"], *gs["Trump voters"]), 1)}
        result["variants"][name] = v

    # Per-party makeup, for reading which parties carry the partisanship.
    result["parties"] = {}
    for p in range(F.P):
        m = first == p
        if not m.any():
            continue
        mv = m & two24
        result["parties"][O[p]] = {
            "share": round(w[m].sum() / w.sum() * 100, 1),
            "dem": round(w[m & (pid3 == "Democrat")].sum() / w[m].sum() * 100, 1),
            "rep": round(w[m & (pid3 == "Republican")].sum() / w[m].sum() * 100, 1),
            "ind": round(w[m & (pid3 == "Independent")].sum() / w[m].sum() * 100, 1),
            "trump2024_two_party": round(w[mv & (v24 == "Trump")].sum() / w[mv].sum() * 100, 1),
            "n": int(m.sum()),
        }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=1))
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
