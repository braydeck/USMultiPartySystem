#!/usr/bin/env python3
"""Task 1: are Party List House seat ranges wider than STV ranges across the re-clustering bootstrap?

Sources (all 1,000 draws, seed 42 + d, re-clustered on data/bootstrap_cache/recluster_k9_four):
  STV   viz/public/data/houseSeatRanges.json   (bootstrap_house.py; 4 maps x 5 depths x 7 stops,
                                                minus double/top7)
        viz/src/data/uncertaintyTurnout*.json  (bootstrap_uncertainty.py; house = double/top7)
  List  viz/src/data/partyListSeatRange.json   (bootstrap_partylist.py; 4 maps x 7 stops, no depth)
  Per draw (this folder, outputs/): list_per_draw.csv (list_per_draw.py, all maps/stops) and
        stv_per_draw_L5.csv (stv_per_draw.py, 5% stop only: a full STV rerun is ~45 min a stop).
Respondents: n = 49,431 CES 2024. Matched configuration = same map and turnout stop; List has no
depth axis, so each List interval is set against STV at every depth on that map and stop.

Width = hi - lo of the payload's 95% interval (2.5th/97.5th percentile, floored/ceiled, widened to
contain the mean). Relative width = width / point seats (STV `observed`, List `point`: the
published parties on the full sample). Seed 42 for the paired draw bootstrap.

  python3 analysis/theory_checks/list_vs_stv_ranges.py
"""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

BASE = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "outputs"
STOPS = ["Turnout", "TurnoutL5", "TurnoutL10", "TurnoutL15", "TurnoutL20", "TurnoutL25", "TurnoutL30"]
MAPS = ["double", "triple", "reserve", "triple_reserve"]
DEPTHS = ["top3", "top5", "top7", "top10", "full"]
rng = np.random.default_rng(42)
pd.set_option("display.width", 220)


def beta_ci(k, n):
    a, b = k + 1, n - k + 1
    return stats.beta.median(a, b), stats.beta.ppf(0.025, a, b), stats.beta.ppf(0.975, a, b)


def prevalence_label(med, lo, hi):
    side = "high" if med > 0.5 else "low"
    if not lo <= 0.5 <= hi:
        return f"{'Clearly' if abs(med - .5) >= .2 else 'Likely'} {side}"
    return f"Possibly {side}" if abs(med - .5) >= .075 else "Mixed signal"


def comparison_label(p):
    return ("Strong" if p >= .95 else "Moderate" if p >= .90 else "Directional" if p >= .80
            else "Inconclusive")


def interval(series, expected):
    """The payload's own rule (analysis/bootstrap/aggregate._seat_stats), for reproduction checks."""
    return (min(int(np.floor(np.percentile(series, 2.5))), math.floor(expected)),
            max(int(np.ceil(np.percentile(series, 97.5))), math.ceil(expected)))


# ---------------------------------------------------------------- committed intervals
hsr = json.loads((BASE / "viz/public/data/houseSeatRanges.json").read_text())
plr = json.loads((BASE / "viz/src/data/partyListSeatRange.json").read_text())
unc = {s: json.loads((BASE / f"viz/src/data/uncertainty{s}.json").read_text()) for s in STOPS}
meta = {"hsr_nDraws": hsr["nDraws"], "hsr_seed": hsr["seed"], "plr_nDraws": plr["nDraws"],
        "plr_seed": plr["seed"], "plr_reclustered": plr["reclustered"],
        "unc_nDraws": sorted({u["nDraws"] for u in unc.values()})}

rows = []
for s in STOPS:
    for m in MAPS:
        L = plr["maps"][m][s]["shares"]
        for d in DEPTHS:
            S = unc[s]["house"]["seats"] if (m, d) == ("double", "top7") else hsr["stops"][s][f"{m}/{d}"]
            for p in L:
                rows.append(dict(stop=s, map=m, depth=d, party=p,
                                 stv_lo=S[p]["lo"], stv_hi=S[p]["hi"], stv_point=S[p]["observed"],
                                 stv_exp=S[p]["expected"],
                                 list_lo=L[p]["lo"], list_hi=L[p]["hi"], list_point=L[p]["point"],
                                 list_exp=L[p]["expected"]))
iv = pd.DataFrame(rows)
iv["stv_w"] = iv.stv_hi - iv.stv_lo
iv["list_w"] = iv.list_hi - iv.list_lo
iv["stv_rel"] = iv.stv_w / iv.stv_point.where(iv.stv_point > 0)
iv["list_rel"] = iv.list_w / iv.list_point.where(iv.list_point > 0)
iv["w_diff"] = iv.list_w - iv.stv_w
iv["rel_diff"] = iv.list_rel - iv.stv_rel
iv["w_ratio"] = iv.list_w / iv.stv_w.where(iv.stv_w > 0)
iv.to_csv(OUT / "intervals_matched.csv", index=False)

# ---------------------------------------------------------------- List per-draw reproduction
ld = pd.read_csv(OUT / "list_per_draw.csv")
n_list_draws = ld[ld.draw >= 0].draw.nunique()
bad = 0
for (m, s, p), g in ld[ld.draw >= 0].groupby(["map", "stop", "party"]):
    e = plr["maps"][m][s]["shares"][p]
    lo, hi = interval(g.seats.values, round(g.seats.mean(), 2))
    pt = int(ld[(ld.draw == -1) & (ld["map"] == m) & (ld.stop == s) & (ld.party == p)].seats.iloc[0])
    bad += (lo, hi, pt) != (e["lo"], e["hi"], e["point"])
meta["list_per_draw_draws"] = int(n_list_draws)
meta["list_per_draw_mismatches"] = int(bad)

# ---------------------------------------------------------------- summaries from intervals
def summarise(df):
    k_raw = int((df.w_diff > 0).sum())
    k_rel = int((df.rel_diff > 0).sum())
    n = len(df)
    out = {}
    for tag, k in (("raw", k_raw), ("rel", k_rel)):
        med, lo, hi = beta_ci(k, n)
        out[tag] = dict(k=k, n=n, ties=int((df.w_diff == 0).sum()) if tag == "raw" else None,
                        lo=lo, hi=hi, label=prevalence_label(med, lo, hi))
    out["median_ratio"] = float(df.w_ratio.median())
    return out


default = iv[(iv.stop == "TurnoutL5") & (iv["map"] == "double") & (iv.depth == "top7")]
summ = {"default": summarise(default)}
per_cfg = iv.groupby(["stop", "map", "depth"]).apply(
    lambda g: pd.Series(dict(k_raw=(g.w_diff > 0).sum(), k_rel=(g.rel_diff > 0).sum(),
                             ties=(g.w_diff == 0).sum(), med_ratio=g.w_ratio.median())))
per_cfg.to_csv(OUT / "per_config_counts.csv")
summ["configs"] = dict(
    n_configs=len(per_cfg),
    k_raw_min=int(per_cfg.k_raw.min()), k_raw_median=float(per_cfg.k_raw.median()),
    k_raw_max=int(per_cfg.k_raw.max()),
    k_rel_min=int(per_cfg.k_rel.min()), k_rel_median=float(per_cfg.k_rel.median()),
    k_rel_max=int(per_cfg.k_rel.max()),
    configs_majority_raw=int((per_cfg.k_raw >= 5).sum()), configs_majority_rel=int((per_cfg.k_rel >= 5).sum()),
    party_configs_raw=f"{int((iv.w_diff > 0).sum())} of {len(iv)} ({int((iv.w_diff == 0).sum())} ties)",
    party_configs_rel=f"{int((iv.rel_diff > 0).sum())} of {int(iv.rel_diff.notna().sum())}",
    median_ratio_all=float(iv.w_ratio.median()),
    median_of_config_median_ratios=float(per_cfg.med_ratio.median()))
per_party = iv.groupby("party").agg(share_cfg_list_wider_raw=("w_diff", lambda x: (x > 0).mean()),
                                    share_cfg_list_wider_rel=("rel_diff", lambda x: (x > 0).mean()),
                                    median_ratio=("w_ratio", "median"),
                                    min_ratio=("w_ratio", "min"), max_ratio=("w_ratio", "max"))
per_party.to_csv(OUT / "per_party_across_configs.csv")
by_depth = iv.groupby("depth").apply(lambda g: pd.Series(dict(
    share_raw=(g.w_diff > 0).mean(), share_rel=(g.rel_diff > 0).mean(), med_ratio=g.w_ratio.median())))
by_map = iv.groupby("map").apply(lambda g: pd.Series(dict(
    share_raw=(g.w_diff > 0).mean(), share_rel=(g.rel_diff > 0).mean(), med_ratio=g.w_ratio.median())))
by_stop = iv.groupby("stop").apply(lambda g: pd.Series(dict(
    share_raw=(g.w_diff > 0).mean(), share_rel=(g.rel_diff > 0).mean(), med_ratio=g.w_ratio.median())))

# ---------------------------------------------------------------- per-draw SDs (5% stop)
sd_tables = {}
stv_path = OUT / "stv_per_draw_L5.csv"
if stv_path.exists():
    sd = pd.read_csv(stv_path)
    # run_house_draw reports only parties that won a seat; a party absent from a draw won 0
    full = pd.MultiIndex.from_product([sorted(sd.draw.unique()), sorted(sd.config.unique()),
                                       sorted(sd.party.unique())], names=["draw", "config", "party"])
    meta["stv_rows_filled_zero"] = int(len(full) - len(sd))
    sd = sd.set_index(["draw", "config", "party"]).reindex(full, fill_value=0).reset_index()
    n_stv = sd[sd.draw >= 0].draw.nunique()
    meta["stv_per_draw_draws"] = int(n_stv)
    if n_stv == 1000:
        # reproduction check against the committed STV intervals
        bad = 0
        for (c, p), g in sd[sd.draw >= 0].groupby(["config", "party"]):
            ref = unc["TurnoutL5"]["house"]["seats"][p] if c == "double/top7" else hsr["stops"]["TurnoutL5"][c][p]
            lo, hi = interval(g.seats.values, round(g.seats.mean(), 2))
            bad += (lo, hi) != (ref["lo"], ref["hi"])
        meta["stv_per_draw_mismatches"] = int(bad)
        S = sd[sd.draw >= 0].pivot_table(index="draw", columns=["config", "party"], values="seats")
        Lw = ld[(ld.draw >= 0) & (ld.stop == "TurnoutL5")].pivot_table(index="draw", columns=["map", "party"],
                                                                         values="seats")
        assert (S.index == Lw.index).all()
        B = 2000
        boot_idx = rng.integers(0, 1000, (B, 1000))
        recs = []
        for c in sorted({c for c, _ in S.columns}):
            m = c.split("/")[0]
            for p in sorted({p for _, p in S.columns}):
                s_, l_ = S[(c, p)].values, Lw[(m, p)].values
                sd_s, sd_l = s_.std(ddof=1), l_.std(ddof=1)
                # paired bootstrap over draws: same resample index for both rules
                bs = s_[boot_idx].std(1, ddof=1)
                bl = l_[boot_idx].std(1, ddof=1)
                ws = np.percentile(s_[boot_idx], 97.5, 1) - np.percentile(s_[boot_idx], 2.5, 1)
                wl = np.percentile(l_[boot_idx], 97.5, 1) - np.percentile(l_[boot_idx], 2.5, 1)
                ratio = bl / np.where(bs > 0, bs, np.nan)
                recs.append(dict(config=c, party=p, stv_sd=sd_s, list_sd=sd_l,
                                 stv_mean=s_.mean(), list_mean=l_.mean(),
                                 stv_cv=sd_s / s_.mean() if s_.mean() else np.nan,
                                 list_cv=sd_l / l_.mean() if l_.mean() else np.nan,
                                 sd_ratio=sd_l / sd_s if sd_s else np.nan,
                                 sd_ratio_lo=np.nanpercentile(ratio, 2.5), sd_ratio_hi=np.nanpercentile(ratio, 97.5),
                                 P_list_sd_gt=(bl > bs).mean(),
                                 P_list_w95_gt=(wl > ws).mean(),
                                 corr_draws=np.corrcoef(s_, l_)[0, 1],
                                 # outlier-resistant scale: a few draws swap or merge parties
                                 mad_ratio=stats.median_abs_deviation(l_) / stats.median_abs_deviation(s_)
                                 if stats.median_abs_deviation(s_) else np.nan))
        sdt = pd.DataFrame(recs)
        sdt["label"] = [comparison_label(max(p, 1 - p)) + (" (List wider)" if p >= .5 else " (STV wider)")
                        for p in sdt.P_list_sd_gt]
        sdt["cv_ratio"] = sdt.list_cv / sdt.stv_cv
        sdt.to_csv(OUT / "sd_L5_per_draw.csv", index=False)
        sd_tables["default"] = sdt[sdt.config == "double/top7"]
        sd_tables["summary"] = dict(
            party_configs=len(sdt),
            list_sd_greater=int((sdt.sd_ratio > 1).sum()),
            list_cv_greater=int((sdt.cv_ratio > 1).sum()),
            strong_list=int((sdt.P_list_sd_gt >= .95).sum()), strong_stv=int((sdt.P_list_sd_gt <= .05).sum()),
            median_sd_ratio=float(sdt.sd_ratio.median()), median_cv_ratio=float(sdt.cv_ratio.median()),
            list_mad_greater=int((sdt.mad_ratio > 1).sum()), median_mad_ratio=float(sdt.mad_ratio.median()))
        dd = sd[(sd.draw >= 0) & (sd.config == "double/top7")].pivot(index="draw", columns="party", values="seats")
        sd_tables["summary"]["default_draws_any_party_80_from_median"] = int(
            ((dd - dd.median()).abs() > 80).any(axis=1).sum())
        dflt = sd_tables["default"]
        k = int((dflt.sd_ratio > 1).sum())
        med, lo, hi = beta_ci(k, 9)
        sd_tables["default_count"] = dict(k=k, n=9, lo=lo, hi=hi, label=prevalence_label(med, lo, hi),
                                          k_cv=int((dflt.cv_ratio > 1).sum()),
                                          median_sd_ratio=float(dflt.sd_ratio.median()))

result = dict(meta=meta, summary=summ, sd=dict(summary=sd_tables.get("summary"),
                                               default_count=sd_tables.get("default_count")))
(OUT / "list_vs_stv_summary.json").write_text(json.dumps(result, indent=1, default=float))
print(json.dumps(result, indent=1, default=float))
print("\nDefaults (double, top7, 5% stop):")
print(default[["party", "stv_point", "stv_lo", "stv_hi", "stv_w", "stv_rel", "list_point", "list_lo",
               "list_hi", "list_w", "list_rel", "w_diff", "rel_diff", "w_ratio"]].round(3).to_string(index=False))
print("\nPer party across", len(per_cfg), "configs:\n", per_party.round(3).to_string())
print("\nBy depth:\n", by_depth.round(3).to_string())
print("\nBy map:\n", by_map.round(3).to_string())
print("\nBy stop:\n", by_stop.round(3).to_string())
if "default" in sd_tables:
    print("\nSDs at defaults:\n", sd_tables["default"].round(3).to_string(index=False))
    sdt = pd.read_csv(OUT / "sd_L5_per_draw.csv")
    print("\nSD ratio by party, all 20 configs at 5%:\n",
          sdt.groupby("party").agg(med_sd_ratio=("sd_ratio", "median"), n_list_gt=("sd_ratio", lambda x: (x > 1).sum()),
                                   med_cv_ratio=("cv_ratio", "median")).round(3).to_string())
    print("\nSD ratio by depth:\n", sdt.assign(depth=sdt.config.str.split("/").str[1]).groupby("depth")
          .agg(med_sd_ratio=("sd_ratio", "median"), n_list_gt=("sd_ratio", lambda x: (x > 1).sum())).round(3).to_string())
