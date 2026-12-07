#!/usr/bin/env python3
"""Are the re-clustering bootstrap's extreme seat draws matching artefacts or real re-partitions?

Provenance
  Respondents: data/processed/efa_factor_scores.csv + typology_cluster_assignments.csv, CES 2024,
    n = 49,431 (row-aligned on caseid; published typology of 2026-11-04, nine live parties).
  Fits: data/bootstrap_cache/recluster_k9_four/draw_0000..0999.pkl (1,000 re-clustering draws,
    DPGMM random_state 42 + d on stratified_indices(state, 42 + d); written by
    analysis/bootstrap/recluster.py, fit 2026-11-04).
  Seats per draw: analysis/theory_checks/outputs/stv_per_draw_L5.csv (double/top7, 5% stop) and
    list_per_draw.csv (double, TurnoutL5), both from the same 1,000 fits (see ../RESULTS.md).
  Run 2026-12-07. Read-only on everything outside analysis/theory_checks/label_switch/.

The matching being audited (recluster.fit_draw): every respondent gets the refit's hard label,
the 9 x 9 cross-tab of refit component by published party is summed with commonpostweight,
each column is divided by that published party's total weight, and linear_sum_assignment
maximises the summed column shares. So the cost is 1 minus the share of each published party
that lands in the component given its ID ("retention").

  python3 analysis/theory_checks/label_switch/label_switch.py
"""
import json
import math
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from scipy.optimize import linear_sum_assignment

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[2]
sys.path.insert(0, str(BASE))
from analysis.bootstrap.resample import stratified_indices  # noqa: E402

PROC = BASE / "data" / "processed"
CACHE = BASE / "data" / "bootstrap_cache" / "recluster_k9_four"
TC = BASE / "analysis" / "theory_checks" / "outputs"
OUT = HERE / "outputs"
OUT.mkdir(exist_ok=True)
SEED = 42
N_DRAWS = 1000
COLS = ["FS_RT", "FS_TR", "FS_SO", "FS_PC"]
NAMES = {0: "CON", 1: "LBR", 2: "STY", 3: "NAT", 5: "LP", 6: "CUP", 7: "OAO", 8: "DSA", 9: "PRG"}
OUTLIER_SEATS = 80          # the brief's definition: some party > 80 seats from its median
NEAR_EMPTY = 0.01           # component holds < 1% of weighted respondents (LP, smallest, is 2.9%)
NEAR_EMPTY_ALT = 0.005
LOW_RET = 0.50              # matched component holds < half of its published party
SLIVER = 0.20               # an outlying party's ID sits on a component holding < 20% of that party
                            # and made up mostly of another party

rng = np.random.default_rng(SEED)

# ------------------------------------------------------------------ inputs
fs = pd.read_csv(PROC / "efa_factor_scores.csv")
typ = pd.read_csv(PROC / "typology_cluster_assignments.csv")
assert (fs.caseid.values == typ.caseid.values).all()
X, w = fs[COLS].values, fs["commonpostweight"].values
pub = typ["cluster"].values
ids = sorted(np.unique(pub))
ref_share = np.array([w[pub == p].sum() for p in ids]) / w.sum()
ref_cent = np.array([np.average(X[pub == p], axis=0, weights=w[pub == p]) for p in ids])
ref_d = np.linalg.norm(ref_cent[:, None] - ref_cent[None], axis=2)
ref_nn = {NAMES[p]: float(np.sort(ref_d[i])[1]) for i, p in enumerate(ids)}
state = fs["inputstate"].values

# ------------------------------------------------------------------ per-draw diagnostics
comp_rows, party_rows, draw_rows = [], [], []
COMPOSITION = {}
for d in range(N_DRAWS):
    f = pickle.loads((CACHE / f"draw_{d:04d}.pkl").read_bytes())
    m = f["model"]
    K = m.n_components
    lab = m.predict(X)
    ct = np.zeros((K, len(ids)))
    for j, p in enumerate(ids):
        ct[:, j] = np.bincount(lab[pub == p], weights=w[pub == p], minlength=K)
    colshare = ct / ct.sum(axis=0, keepdims=True)          # share of published party j in comp k
    rowtot = ct.sum(axis=1)
    rowshare = ct / np.maximum(rowtot[:, None], 1e-12)       # share of comp k that is party j
    share_full = rowtot / w.sum()
    idx = stratified_indices(state, seed=42 + d)
    share_rs = np.bincount(lab[idx], weights=w[idx], minlength=K) / w[idx].sum()
    # reproduce the cached assignment exactly
    ri, ci = linear_sum_assignment(-colshare)
    c2p = {int(r): int(ids[c]) for r, c in zip(ri, ci)}
    assert c2p == f["comp_to_id"], f"draw {d}: matching not reproduced"
    # nearest reference by the model's component mean (defined even for an empty component)
    cdist = np.linalg.norm(m.means_[:, None] - ref_cent[None], axis=2)
    near_cent = cdist.argmin(axis=1)
    near_row = rowshare.argmax(axis=1)                       # published party that makes up most of comp
    near_col = colshare.argmax(axis=1)                       # published party this comp captures most of
    home = colshare.argmax(axis=0)                           # comp holding most of each published party
    nonempty = share_full >= NEAR_EMPTY
    for k in range(K):
        a = ids.index(c2p[k])
        top = np.argsort(-rowshare[k])[:3]
        COMPOSITION[(d, k)] = " ".join(f"{NAMES[ids[j]]}{rowshare[k, j]:.0%}" for j in top)
        comp_rows.append(dict(
            draw=d, comp=k, assigned=NAMES[c2p[k]], mix_weight=float(m.weights_[k]),
            share_full=float(share_full[k]), share_resample=float(share_rs[k]),
            near_row=NAMES[ids[near_row[k]]], near_row_purity=float(rowshare[k, near_row[k]]),
            near_col=NAMES[ids[near_col[k]]], near_cent=NAMES[ids[near_cent[k]]],
            purity_assigned=float(rowshare[k, a]), retention_assigned=float(colshare[k, a]),
            cent_dist_assigned=float(cdist[k, a]), cent_dist_nearest=float(cdist[k, near_cent[k]])))
    inv = {p: k for k, p in c2p.items()}
    for j, p in enumerate(ids):
        k = inv[p]
        party_rows.append(dict(draw=d, party=NAMES[p], comp=k, retention=float(colshare[k, j]),
                               purity=float(rowshare[k, j]), cent_dist=float(cdist[k, j]),
                               comp_share=float(share_full[k]), ref_share=float(ref_share[j]),
                               home_comp=int(home[j]), home_share=float(colshare[home[j], j]),
                               home_is_assigned=bool(home[j] == k)))
    # ---- flags (components below NEAR_EMPTY are excluded from the mislabel/split tests)
    ne = np.flatnonzero(nonempty)
    mis_row = [NAMES[c2p[k]] + "<-" + NAMES[ids[near_row[k]]] for k in ne if ids[near_row[k]] != c2p[k]]
    mis_cent = [NAMES[c2p[k]] + "<-" + NAMES[ids[near_cent[k]]] for k in ne if ids[near_cent[k]] != c2p[k]]
    rr = pd.Series(near_row[ne]).value_counts()
    split = [NAMES[ids[j]] for j in rr[rr > 1].index]
    rc_ = pd.Series(near_cent[ne]).value_counts()
    split_cent = [NAMES[ids[j]] for j in rc_[rc_ > 1].index]
    hh = pd.Series(home).value_counts()
    merge = ["+".join(NAMES[ids[j]] for j in np.flatnonzero(home == k)) for k in hh[hh > 1].index]
    near_empty = [NAMES[c2p[k]] for k in range(K) if share_full[k] < NEAR_EMPTY]
    near_empty_alt = [NAMES[c2p[k]] for k in range(K) if share_full[k] < NEAR_EMPTY_ALT]
    low_ret = [NAMES[p] for j, p in enumerate(ids) if colshare[inv[p], j] < LOW_RET]
    draw_rows.append(dict(
        draw=d, n_nonempty_1pct=int(nonempty.sum()), n_nonempty_05pct=int((share_full >= NEAR_EMPTY_ALT).sum()),
        n_eff_mixweight=f["n_eff"], converged=f["converged"],
        min_retention=float(min(colshare[inv[p], j] for j, p in enumerate(ids))),
        mislabel_overlap=";".join(mis_row), mislabel_centroid=";".join(mis_cent),
        split_overlap=";".join(split), split_centroid=";".join(split_cent), merge=";".join(merge),
        near_empty=";".join(near_empty), near_empty_05=";".join(near_empty_alt), low_retention=";".join(low_ret)))

comp = pd.DataFrame(comp_rows)
party = pd.DataFrame(party_rows)
dr = pd.DataFrame(draw_rows).set_index("draw")
comp.to_csv(OUT / "components_per_draw.csv", index=False)
party.to_csv(OUT / "matching_cost_per_party.csv", index=False)

# ------------------------------------------------------------------ seats and outliers
stv = pd.read_csv(TC / "stv_per_draw_L5.csv")
stv = stv[(stv.draw >= 0) & (stv.config == "double/top7")].pivot(index="draw", columns="party", values="seats")
stv = stv.reindex(index=range(N_DRAWS), columns=list(NAMES.values())).fillna(0).astype(int)  # absent = 0
lst = pd.read_csv(TC / "list_per_draw.csv")
lst = lst[(lst.draw >= 0) & (lst["map"] == "double") & (lst["stop"] == "TurnoutL5")]
lst = lst.pivot(index="draw", columns="party", values="seats").reindex(
    index=range(N_DRAWS), columns=list(NAMES.values())).fillna(0).astype(int)


def outliers(S):
    dev = (S - S.median()).abs()
    hit = dev > OUTLIER_SEATS
    parties = hit.apply(lambda r: ";".join(r.index[r]), axis=1)
    return hit.any(axis=1), parties


dr["stv_outlier"], dr["stv_outlier_parties"] = outliers(stv)
dr["list_outlier"], dr["list_outlier_parties"] = outliers(lst)
assert dr.stv_outlier.sum() == 43, dr.stv_outlier.sum()   # the count quoted in ../RESULTS.md

FLAGS = {"mislabel_overlap": "assigned party is not the party most of the component's voters belong to",
         "mislabel_centroid": "assigned party is not the nearest published centroid to the component mean",
         "split_overlap": "two non-empty components are mostly the same published party",
         "split_centroid": "two non-empty components share a nearest published centroid",
         "merge": "one component holds the largest share of two or more published parties",
         "near_empty": "a component holds < 1% of weighted respondents",
         "near_empty_05": "a component holds < 0.5% of weighted respondents",
         "low_retention": "a party's matched component holds < 50% of that published party"}
for fl in FLAGS:
    dr["f_" + fl] = dr[fl].str.len() > 0
# a label switch in the strict sense: the overlap-majority map is one-to-one but the Hungarian
# assignment departs from it
# any party whose ID sits on a component holding < SLIVER of it and made up mostly of another party
pm = party.merge(comp[["draw", "comp", "near_row"]], on=["draw", "comp"])
sl = pm[(pm.retention < SLIVER) & (pm.near_row != pm.party)]
dr["sliver"] = sl.groupby("draw").party.apply(";".join).reindex(dr.index).fillna("")
FLAGS["sliver"] = "a party's ID sits on a component holding < 20% of it and mostly of another party"
dr["f_sliver"] = dr["sliver"].str.len() > 0
dr["f_pure_switch"] = dr.f_mislabel_overlap & ~dr.f_split_overlap & (dr.n_nonempty_1pct == 9)
dr["f_any_matching"] = dr[["f_mislabel_overlap", "f_mislabel_centroid", "f_split_overlap",
                           "f_split_centroid", "f_merge", "f_near_empty"]].any(axis=1)


def involves(row, fl, parties):
    """Does flag `fl` in this draw name any of the outlying parties?"""
    txt = row[fl]
    if not txt or not parties:
        return False
    toks = set(txt.replace("<-", ";").replace("+", ";").split(";"))
    return bool(toks & set(parties.split(";")))


for sys_ in ("stv", "list"):
    for fl in list(FLAGS):
        dr[f"{sys_}_inv_{fl}"] = [involves(r, fl, r[f"{sys_}_outlier_parties"]) for _, r in dr.iterrows()]
dr.to_csv(OUT / "flags_per_draw.csv")


def beta(k, n):
    a, b = k + 1, n - k + 1
    return stats.beta.median(a, b), stats.beta.ppf(.025, a, b), stats.beta.ppf(.975, a, b)


def prev_label(med, lo, hi):
    side = "high" if med >= .5 else "low"
    crosses = lo <= .5 <= hi
    dist = abs(med - .5)
    if not crosses:
        return ("Clearly " if dist >= .2 else "Likely ") + side
    return ("Possibly " + side) if dist >= .075 else "Mixed signal"


def comp_label(p):
    q = max(p, 1 - p)
    lab = "Strong" if q >= .95 else "Moderate" if q >= .90 else "Directional" if q >= .80 else "Inconclusive"
    return lab


def compare(k_a, n_a, k_b, n_b, n=100000):
    r = np.random.default_rng(SEED)
    a = r.beta(k_a + 1, n_a - k_a + 1, n)
    b = r.beta(k_b + 1, n_b - k_b + 1, n)
    return float((b > a).mean()), float(np.percentile(b - a, 2.5)), float(np.percentile(b - a, 97.5))


xtab = []
for sys_ in ("stv", "list"):
    out_mask = dr[f"{sys_}_outlier"]
    n_o, n_n = int(out_mask.sum()), int((~out_mask).sum())
    for fl in list(FLAGS) + ["pure_switch", "any_matching"]:
        col = dr["f_" + fl]
        k_o, k_n = int(col[out_mask].sum()), int(col[~out_mask].sum())
        k_inv = int(dr.loc[out_mask, f"{sys_}_inv_{fl}"].sum()) if fl in FLAGS else None
        med, lo, hi = beta(k_o, n_o)
        p, dlo, dhi = compare(k_n, n_n, k_o, n_o)
        xtab.append(dict(system=sys_, flag=fl, outliers_flagged=k_o, n_outliers=n_o,
                         outliers_flag_names_outlier_party=k_inv,
                         outlier_rate=med, outlier_lo=lo, outlier_hi=hi, outlier_label=prev_label(med, lo, hi),
                         nonoutliers_flagged=k_n, n_nonoutliers=n_n, nonoutlier_rate=k_n / n_n,
                         P_outlier_rate_gt=p, diff_lo=dlo, diff_hi=dhi, diff_label=comp_label(p)))
xtab = pd.DataFrame(xtab)
xtab.to_csv(OUT / "flag_by_outlier.csv", index=False)

# ------------------------------------------------------------------ the outlier draws themselves
def detail(sys_, S):
    rows = []
    med = S.median()
    for d in dr.index[dr[f"{sys_}_outlier"]]:
        for p in dr.at[d, f"{sys_}_outlier_parties"].split(";"):
            pr = party[(party.draw == d) & (party.party == p)].iloc[0]
            c = comp[(comp.draw == d) & (comp.comp == pr.comp)].iloc[0]
            # where did the published party's voters go? top two refit components, by their assigned id
            sub = comp[comp.draw == d].set_index("comp")
            mix = COMPOSITION[(d, int(pr.comp))]
            rows.append(dict(system=sys_, draw=d, party=p, seats=int(S.at[d, p]), median=float(med[p]),
                             retention=round(pr.retention, 3), purity=round(pr.purity, 3),
                             comp_share=round(pr.comp_share, 4), ref_share=round(pr.ref_share, 4),
                             cent_dist=round(pr.cent_dist, 3), comp_majority=c.near_row,
                             comp_nearest_centroid=c.near_cent,
                             home_is_assigned=pr.home_is_assigned,
                             home_comp_assigned_to=sub.at[pr.home_comp, "assigned"],
                             home_share=round(pr.home_share, 3),
                             flags=";".join(fl for fl in FLAGS if dr.at[d, "f_" + fl]),
                             split=dr.at[d, "split_overlap"], merge=dr.at[d, "merge"],
                             mislabel=dr.at[d, "mislabel_overlap"],
                             comp_makeup=mix,
                             mechanism=("boundary shift, names follow voters" if not dr.at[d, "f_any_matching"]
                                        else "name on a sliver of another party"
                                        if pr.retention < SLIVER and c.near_row != p
                                        else "split/merge, name on a real piece")))
    return pd.DataFrame(rows)


det = pd.concat([detail("stv", stv), detail("list", lst)])
det.to_csv(OUT / "outlier_draw_detail.csv", index=False)

# ------------------------------------------------------------------ intervals with flagged draws dropped
def interval(x):
    x = np.asarray(x, float)
    e = round(x.mean(), 2)
    return (min(int(np.floor(np.percentile(x, 2.5))), math.floor(e)),
            max(int(np.ceil(np.percentile(x, 97.5))), math.ceil(e)))


# committed payload check: the full-1000 STV default interval must match uncertaintyTurnoutL5.json
unc = json.loads((BASE / "viz/src/data/uncertaintyTurnoutL5.json").read_text())["house"]["seats"]
plr = json.loads((BASE / "viz/src/data/partyListSeatRange.json").read_text())["maps"]["double"]["TurnoutL5"]["shares"]
mism = sum(interval(stv[p]) != (unc[p]["lo"], unc[p]["hi"]) for p in NAMES.values()) + \
       sum(interval(lst[p]) != (plr[p]["lo"], plr[p]["hi"]) for p in NAMES.values())

EXCL = ["any_matching", "sliver", "mislabel_overlap", "split_overlap", "merge", "near_empty", "low_retention"]
B = 2000
bidx = rng.integers(0, N_DRAWS, (B, N_DRAWS))
ivrows = []
for sys_, S in (("stv", stv), ("list", lst)):
    for ex in EXCL + ["outlier"]:
        keep = ~(dr[f"{sys_}_outlier"] if ex == "outlier" else dr["f_" + ex]).values
        for p in NAMES.values():
            x = S[p].values
            lo0, hi0 = interval(x)
            lo1, hi1 = interval(x[keep])
            # bootstrap over draws: how often is the reduced set's 95% width narrower than the full set's
            wf = np.percentile(x[bidx], 97.5, 1) - np.percentile(x[bidx], 2.5, 1)
            wk = np.array([np.percentile(x[b][keep[b]], 97.5) - np.percentile(x[b][keep[b]], 2.5)
                           for b in bidx])
            # ties (common for small parties on integer seats) count half each way
            pn = float((wk < wf).mean() + 0.5 * (wk == wf).mean())
            ivrows.append(dict(system=sys_, excluded=ex, n_kept=int(keep.sum()), party=p,
                               lo_all=lo0, hi_all=hi0, width_all=hi0 - lo0,
                               lo_kept=lo1, hi_kept=hi1, width_kept=hi1 - lo1,
                               width_change=(hi1 - lo1) - (hi0 - lo0), P_tie=float((wk == wf).mean()),
                               P_narrower=pn, label=comp_label(pn) + (" (narrower)" if pn >= .5 else " (wider)")))
iv = pd.DataFrame(ivrows)
iv.to_csv(OUT / "intervals_excluding_flagged.csv", index=False)

# ------------------------------------------------------------------ draw-level mechanism
RANK = {"name on a sliver of another party": 0, "split/merge, name on a real piece": 1,
        "boundary shift, names follow voters": 2}
mech = (det.assign(r=det.mechanism.map(RANK)).sort_values("r").groupby(["system", "draw"]).mechanism.first()
        .reset_index())
mech_counts = mech.groupby(["system", "mechanism"]).size().unstack(0).fillna(0).astype(int)

# how far the flagged-but-not-outlier draws move a party, against unflagged draws
dev = {s_: (S - S.median()).abs().max(axis=1) for s_, S in (("stv", stv), ("list", lst))}
devtab = pd.DataFrame({f"{s_}_maxdev_{g}": dev[s_][m].describe(percentiles=[.5, .9]).round(1)
                       for s_ in dev for g, m in (("flagged_nonoutlier", dr.f_any_matching & ~dr[f"{s_}_outlier"]),
                                                  ("unflagged", ~dr.f_any_matching))})

# fragility: the outlier threshold
thr = []
for s_ in dev:
    for t in (50, 60, 80, 100, 120):
        o = dev[s_] > t
        thr.append(dict(system=s_, threshold=t, outliers=int(o.sum()), flagged=int((o & dr.f_any_matching).sum()),
                        nonoutliers_flagged=int((~o & dr.f_any_matching).sum())))
thr = pd.DataFrame(thr)
thr.to_csv(OUT / "outlier_threshold_sensitivity.csv", index=False)

# Could any one-to-one naming keep every party near its usual size? In one dimension, pairing
# sorted component shares with sorted published shares minimises the largest size gap, so this
# is a floor on the worst party's share gap under ANY one-to-one relabelling. List seats track
# first-choice share almost one-for-one (873 seats), so 80 seats is about 0.092 of the vote.
ref_sorted = np.sort(ref_share)
gap = comp.groupby("draw").share_full.apply(lambda x: float(np.max(np.abs(np.sort(x.values) - ref_sorted))))
gap_assigned = party.assign(g=(party.comp_share - party.ref_share).abs()).groupby("draw").g.max()
dr["best_relabel_gap"] = gap
dr["assigned_gap"] = gap_assigned
dr.to_csv(OUT / "flags_per_draw.csv")
relabel = {s_: dict(
    outliers=int(dr[f"{s_}_outlier"].sum()),
    best_gap_median_outliers=float(gap[dr[f"{s_}_outlier"]].median()),
    best_gap_median_others=float(gap[~dr[f"{s_}_outlier"]].median()),
    assigned_gap_median_outliers=float(gap_assigned[dr[f"{s_}_outlier"]].median()),
    outliers_best_gap_ge_0092=int((gap[dr[f"{s_}_outlier"]] >= 80 / 873).sum()),
    outliers_best_gap_ge_005=int((gap[dr[f"{s_}_outlier"]] >= 0.05).sum()),
    nonoutliers_best_gap_ge_005=int((gap[~dr[f"{s_}_outlier"]] >= 0.05).sum()),
    by_mechanism={m_: dict(n=int(len(g_)), best_gap_median=float(gap[g_.draw].median()),
                           best_gap_min=float(gap[g_.draw].min()), assigned_gap_median=float(gap_assigned[g_.draw].median()))
                  for m_, g_ in mech[mech.system == s_].groupby("mechanism")})
    for s_ in ("stv", "list")}

# fragility: the low-retention cutoff
ret_sens = {str(c): int((party.groupby("draw").retention.min() < c).sum()) for c in (.3, .4, .5, .6)}
ret_sens_out = {str(c): int(((party.groupby("draw").retention.min() < c) & dr.stv_outlier).sum()) for c in (.3, .4, .5, .6)}

# ------------------------------------------------------------------ summary
summ = dict(
    n_draws=N_DRAWS, payload_interval_mismatches=int(mism),
    ref_share={NAMES[p]: round(float(s), 4) for p, s in zip(ids, ref_share)},
    ref_nearest_centroid_distance={k: round(v, 3) for k, v in ref_nn.items()},
    nonempty_1pct=dr.n_nonempty_1pct.value_counts().sort_index().to_dict(),
    nonempty_05pct=dr.n_nonempty_05pct.value_counts().sort_index().to_dict(),
    n_eff_mixweight=dr.n_eff_mixweight.value_counts().sort_index().to_dict(),
    not_converged=int((~dr.converged).sum()),
    flag_counts={fl: int(dr["f_" + fl].sum()) for fl in list(FLAGS) + ["pure_switch", "any_matching"]},
    retention_quantiles=party.groupby("party").retention.quantile([.01, .025, .05, .5]).unstack().round(3).to_dict("index"),
    purity_quantiles=party.groupby("party").purity.quantile([.01, .025, .05, .5]).unstack().round(3).to_dict("index"),
    stv_outliers=int(dr.stv_outlier.sum()), list_outliers=int(dr.list_outlier.sum()),
    both_outliers=int((dr.stv_outlier & dr.list_outlier).sum()),
    stv_outlier_party_counts=pd.Series(";".join(dr.stv_outlier_parties[dr.stv_outlier]).split(";")).value_counts().to_dict(),
    mechanism_counts=mech_counts.to_dict(),
    best_relabel=relabel,
    not_converged_outliers_stv=int((~dr.converged & dr.stv_outlier).sum()),
    min_component_share_full=float(comp.share_full.min()),
    min_component_share_resample=float(comp.share_resample.min()),
    low_retention_draws_by_cutoff=ret_sens, low_retention_stv_outliers_by_cutoff=ret_sens_out,
    list_outlier_party_counts=pd.Series(";".join(dr.list_outlier_parties[dr.list_outlier]).split(";")).value_counts().to_dict(),
)
(OUT / "summary.json").write_text(json.dumps(summ, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o)))
pd.set_option("display.width", 220)
print(json.dumps(summ, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o)))
print(xtab.round(3).to_string(index=False))
print(det.to_string(index=False))
print(mech_counts.to_string())
print(devtab.to_string())
print(thr.to_string(index=False))
print(iv[iv.excluded.isin(["any_matching", "outlier"])].round(3).to_string(index=False))
