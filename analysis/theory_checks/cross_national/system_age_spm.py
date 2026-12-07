"""Follow-up: fragmentation against electoral-system age and democratic age, and Seat Product
Model residuals by executive type.

Data provenance
---------------
- CSES IMD (release 2024-02-27) via cross_national.load_imd / election_frame: the 67 restricted
  elections (proportional, democracy, lowest-tier mean magnitude 4-12; 1996-2019, 20 countries) and,
  as a check, every proportional democracy lower-house election study (122 studies 1996-2021,
  deduplicated to one row per national election).
- DES v5.0 (Bormann and Golder, 1919-2021), ./data/des/es_data-v5_0.csv: electoral-system histories,
  regime type (`regime`, Cheibub-Gandhi-Vreeland, end of election year), presidential elections
  (`presidential` = 1, `date`, `preselecrule`), assembly size (`seats`), ENP histories.
- V-Dem slim cache, polarization/data/raw/vdem_slim.parquet (v2x_regime, 1900-2025): democratic
  spells (v2x_regime >= 2, electoral or liberal democracy).

Run after cross_national.py:  python3 analysis/theory_checks/cross_national/system_age_spm.py
Seed 42. Outputs (./outputs/): age_elections.csv, age_slopes.csv, age_first_vs_later.csv,
age_runs.csv, spm_elections.csv, spm_cells.csv, spm_contrasts.csv, age_spm_log.txt.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

import cross_national as cn

HERE = Path(__file__).resolve().parent
OUT = HERE / "outputs"
VDEM = cn.REPO / "polarization" / "data" / "raw" / "vdem_slim.parquet"
N_BOOT = 10000
GAP_YEARS = 6          # a gap this long between democratic elections ends a system spell
MAG_CHANGE = 0.25      # narrow definition: a >25% change in lowest-tier magnitude is a new system
DES_START_YEARS = {1919, 1920, 1921, 1922}  # a run that starts at DES's first years is censored
rng = np.random.default_rng(cn.SEED)
LOG: list[str] = []


def log(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    LOG.append(s)


DES_COUNTRY = {"ARG": ["Argentina"], "AUT": ["Austria"], "BEL": ["Belgium"], "BRA": ["Brazil"],
               "BGR": ["Bulgaria"], "CHL": ["Chile"], "CRI": ["Costa Rica"], "HRV": ["Croatia"],
               "CZE": ["Czech Republic"], "DNK": ["Denmark"], "EST": ["Estonia"],
               "FIN": ["Finland"], "GRC": ["Greece"], "ISL": ["Iceland"], "IRL": ["Ireland"],
               "ISR": ["Israel"], "ITA": ["Italy"], "LVA": ["Latvia"], "MNE": ["Montenegro"],
               "NLD": ["Netherlands"], "NOR": ["Norway"], "PER": ["Peru"], "POL": ["Poland"],
               "PRT": ["Portugal"], "ROU": ["Romania"], "SRB": ["Serbia", "Republic of Serbia"],
               "SVK": ["Slovakia"], "SVN": ["Slovenia"], "ZAF": ["South Africa"],
               "ESP": ["Spain"], "SWE": ["Sweden"], "CHE": ["Switzerland"], "TUN": ["Tunisia"],
               "URY": ["Uruguay"]}
PRES_RULE = {1: "plurality", 2: "runoff (absolute majority)", 3: "runoff (qualified majority)",
             4: "electoral college", 5: "alternative vote"}
REGIME = {0: "parliamentary", 1: "semi-presidential", 2: "presidential"}
IMD_REGIME = {1: "parliamentary", 2: "semi-presidential", 3: "presidential"}


# --------------------------------------------------------------------------- system runs
def system_runs(h: pd.DataFrame, narrow: bool) -> pd.Series:
    """Label each DES lower-house election of one country with the start year of its system run.
    Broad: a run continues while elecrule is unchanged and elections are <= GAP_YEARS apart.
    Narrow: also breaks on a change of lowest-tier formula, of linked tiers, or of lowest-tier
    magnitude by more than MAG_CHANGE."""
    h = h.sort_values("date_p")
    start, prev = None, None
    out = []
    for _, r in h.iterrows():
        new = prev is None or r["elecrule"] != prev["elecrule"] or \
            (r["year"] - prev["year"]) > GAP_YEARS
        if narrow and prev is not None and not new:
            if r["tier1_formula"] != prev["tier1_formula"]:
                new = True
            if pd.notna(r["multi_linked"]) and pd.notna(prev["multi_linked"]) and \
                    r["multi_linked"] != prev["multi_linked"]:
                new = True
            m0, m1 = prev["tier1_avemag"], r["tier1_avemag"]
            if m0 > 0 and m1 > 0 and abs(m1 / m0 - 1) > MAG_CHANGE:
                new = True
        if new:
            start = r["year"]
        out.append(start)
        prev = r
    return pd.Series(out, index=h.index)


def vdem_spell_start() -> dict:
    v = pd.read_parquet(VDEM)
    starts = {}
    for c, x in v.groupby("country_text_id"):
        x = x.sort_values("year")
        s = None
        for y, reg in zip(x["year"].astype(int), x["v2x_regime"]):
            if reg >= 2 and s is None:
                s = y
            elif not reg >= 2:
                s = None
            starts[(c, y)] = s
    return starts


# --------------------------------------------------------------------------- statistics
def cluster_slope(d: pd.DataFrame, x: str, y: str, within: bool) -> dict:
    d = d[[x, y, "ck"]].dropna().copy()
    if within:
        d = d[d.groupby("ck")[x].transform("nunique") > 1]
        d[x] = d[x] - d.groupby("ck")[x].transform("mean")
        d[y] = d[y] - d.groupby("ck")[y].transform("mean")
    groups = list(d.groupby("ck").indices.values())
    X, Y = d[x].to_numpy() / 10.0, d[y].to_numpy()   # slope per decade

    def slope(ii):
        xx, yy = X[ii], Y[ii]
        if np.var(xx) == 0:
            return np.nan
        return np.cov(xx, yy, bias=True)[0, 1] / np.var(xx)

    b = slope(np.arange(len(X))) if len(X) > 1 else np.nan
    bs = np.array([slope(np.concatenate([groups[j] for j in
                                         rng.integers(0, len(groups), len(groups))]))
                   for _ in range(N_BOOT)]) if len(groups) > 1 else np.array([np.nan])
    bs = bs[~np.isnan(bs)]
    pneg = float((bs < 0).mean()) if len(bs) else np.nan
    return {"n_elections": len(d), "n_countries": len(groups), "slope_per_decade": b,
            "lo": np.percentile(bs, 2.5) if len(bs) else np.nan,
            "hi": np.percentile(bs, 97.5) if len(bs) else np.nan, "P(slope<0)": pneg,
            "signal": cn.label(max(pneg, 1 - pneg)) if len(bs) else "not computed"}


def cluster_mean(d: pd.DataFrame, col: str) -> tuple:
    d = d[[col, "ck"]].dropna()
    g = [x[col].to_numpy() for _, x in d.groupby("ck")]
    if not g:
        return np.nan, np.nan, np.nan, np.array([])
    bs = np.array([np.mean(np.concatenate([g[j] for j in rng.integers(0, len(g), len(g))]))
                   for _ in range(N_BOOT)])
    return d[col].mean(), np.percentile(bs, 2.5), np.percentile(bs, 97.5), bs


# --------------------------------------------------------------------------- main
def main():
    df = cn.load_imd()
    des = cn.load_des()
    e = cn.election_frame(df, des)
    names_ok = e.index
    e["ck"] = [s[:3] for s in names_ok]
    e["date_p"] = pd.to_datetime(e["date"], errors="coerce")

    # largest party for every study (same rules as Part B)
    first = df.groupby("IMD1004").first()
    big = {}
    for sid, f in first.iterrows():
        seats, _, _, _ = cn.seat_shares(f)
        big[sid] = max(seats.values()) if seats else np.nan
    e["first_seat_share"] = pd.Series(big)
    e["enpp"] = e["imd_enpp"].fillna(e["des_enpp"].where(e["des_enpp"] > 0))
    e["enep"] = e["imd_enep"].fillna(e["des_enep"].where(e["des_enep"] > 0))
    e["data_flag"] = [cn.DATA_FLAGS.get(s, "") for s in e.index]
    # Belgian regional samples carry within-region seat shares
    e.loc[e["data_flag"] != "", "first_seat_share_clean"] = np.nan
    e.loc[e["data_flag"] == "", "first_seat_share_clean"] = e["first_seat_share"]

    allpr = e[(e["family"] == "Proportional") & (e["democracy"] == True)  # noqa: E712
              & e["election_type"].isin([10, 12, 13])].copy()
    # one row per national election: Belgium's regional samples share national ENP
    allpr = allpr[~allpr.index.isin(["BELW1999", "BELW2019"])]
    restricted = allpr[allpr["mag"].between(cn.MAG_LO, cn.MAG_HI)]
    restricted_ids = set(pd.read_csv(OUT / "part_b_restricted.csv", index_col=0).index) - {"BELW1999"}
    log(f"[samples] restricted {len(restricted)} elections (Part B's 67 less the Wallonia duplicate; "
        f"matches Part B: {set(restricted.index) == restricted_ids}); all PR democracies "
        f"{len(allpr)} elections, {allpr['ck'].nunique()} countries")

    # ---- DES histories and runs
    leg = des.copy()
    leg["country_s"] = leg["country"].str.strip()
    hist_rows = []
    for ck, cands in DES_COUNTRY.items():
        h = leg[leg["country_s"].isin(cands)].sort_values("date_p").copy()
        if h.empty:
            continue
        h["ck"] = ck
        h["run_broad"] = system_runs(h, narrow=False)
        h["run_narrow"] = system_runs(h, narrow=True)
        hist_rows.append(h)
    H = pd.concat(hist_rows)
    first_des_year = H.groupby("ck")["year"].min()
    for k in ["broad", "narrow"]:
        H[f"censored_{k}"] = [(r[f"run_{k}"] == first_des_year[r["ck"]]) and
                              (r[f"run_{k}"] in DES_START_YEARS) for _, r in H.iterrows()]
    H[["ck", "country", "date", "year", "elecrule", "tier1_formula", "multi_linked",
       "tier1_avemag", "enep", "enpp", "run_broad", "run_narrow", "censored_broad",
       "censored_narrow"]].to_csv(OUT / "age_runs.csv", index=False, float_format="%.3f")

    # attach run start to each CSES election: the last DES election on or before its date
    vd = vdem_spell_start()
    rows = []
    for sid, r in allpr.iterrows():
        h = H[(H["ck"] == r["ck"]) & (H["date_p"] <= r["date_p"] + pd.Timedelta(days=60))]
        o = {"study": sid}
        if len(h):
            last = h.iloc[-1]
            o.update({"run_broad": last["run_broad"], "run_narrow": last["run_narrow"],
                      "censored_broad": last["censored_broad"],
                      "censored_narrow": last["censored_narrow"],
                      "after_des": abs((last["date_p"] - r["date_p"]).days) > 60})
        o["dem_start"] = vd.get((r["ck"], int(r["year"])))
        rows.append(o)
    R = pd.DataFrame(rows).set_index("study")
    allpr = allpr.join(R)
    allpr["age_broad"] = allpr["year"] - allpr["run_broad"]
    allpr["age_narrow"] = allpr["year"] - allpr["run_narrow"]
    allpr["age_dem"] = allpr["year"] - allpr["dem_start"]
    allpr["dem_censored"] = allpr["dem_start"] == 1900
    restricted = allpr[allpr["mag"].between(cn.MAG_LO, cn.MAG_HI)]

    log("[age] studies after DES coverage (system assumed unchanged since last DES election): "
        + ", ".join(allpr.index[allpr["after_des"] == True]))  # noqa: E712
    for k in ["broad", "narrow"]:
        cen = allpr[allpr[f"censored_{k}"] == True]  # noqa: E712
        log(f"[age] {k}: run start is DES's first year (adoption on or before it) for "
            f"{cen['ck'].nunique()} countries: {sorted(cen['ck'].unique())}")
    log("[age] V-Dem spell starts at 1900, the cache's first year (censored): "
        f"{sorted(allpr.loc[allpr['dem_censored'], 'ck'].unique())}")
    log("[age] no V-Dem democratic spell covering the election year: "
        f"{sorted(allpr.index[allpr['dem_start'].isna()])}")
    keep = ["label", "year", "ck", "mag", "comp_tier", "enep", "enpp", "first_seat_share",
            "first_seat_share_clean", "data_flag", "run_broad", "run_narrow", "censored_broad",
            "censored_narrow", "after_des", "age_broad", "age_narrow", "dem_start", "age_dem",
            "dem_censored"]
    allpr["restricted"] = allpr.index.isin(restricted.index)
    allpr[keep + ["restricted"]].to_csv(OUT / "age_elections.csv", float_format="%.3f")

    # ---- slopes per decade
    srows = []
    # DES codes Greece's reinforced PR as List PR in some elections and mixed dependent in others
    # (2007-2015), so its broad runs start at 2007 or 2015; the Greece-dropped rows check that
    age_samples = [("restricted", restricted), ("all PR democracies", allpr),
                   ("restricted, Greece dropped", restricted[restricted["ck"] != "GRC"]),
                   ("all PR democracies, Greece dropped", allpr[allpr["ck"] != "GRC"])]
    for sname, S in age_samples:
        for age in ["age_broad", "age_narrow", "age_dem"]:
            cen = {"age_broad": "censored_broad", "age_narrow": "censored_narrow",
                   "age_dem": "dem_censored"}[age]
            for cset, SS in [("all", S), ("uncensored", S[S[cen] != True])]:  # noqa: E712
                for y in ["enpp", "enep", "first_seat_share_clean"]:
                    for within in [False, True]:
                        srows.append({"sample": sname, "age": age, "censored": cset, "y": y,
                                      "model": "within country" if within else "pooled",
                                      **cluster_slope(SS, age, y, within)})
    SL = pd.DataFrame(srows)
    SL.to_csv(OUT / "age_slopes.csv", index=False, float_format="%.4f")

    # ---- first election after an adoption against later ones
    frows = []
    for sname, S in age_samples:
        for k in ["broad", "narrow"]:
            # DES histories: runs current at a sample election, uncensored, with >= 2 elections
            runs = S[S[f"censored_{k}"] == False][["ck", f"run_{k}"]].drop_duplicates()  # noqa: E712
            diffs = []
            for _, rr in runs.iterrows():
                h = H[(H["ck"] == rr["ck"]) & (H[f"run_{k}"] == rr[f"run_{k}"])].sort_values("date_p")
                for y in ["enpp", "enep"]:
                    v = h[y].where(h[y] > 0).dropna()
                    if len(v) >= 2 and h[y].iloc[0] > 0:
                        diffs.append({"ck": rr["ck"], "run": rr[f"run_{k}"], "y": y,
                                      "first": h[y].iloc[0], "later_mean": h[y].iloc[1:][h[y].iloc[1:] > 0].mean(),
                                      "n_later": int((h[y].iloc[1:] > 0).sum())})
            D = pd.DataFrame(diffs)
            for y in ["enpp", "enep"]:
                Dy = D[D["y"] == y].copy()
                if Dy.empty:
                    continue
                Dy["diff"] = Dy["first"] - Dy["later_mean"]
                Dy["ck"] = Dy["ck"] + Dy["run"].astype(str)   # resample runs
                m, lo, hi, bs = cluster_mean(Dy, "diff")
                p = float((bs > 0).mean())
                frows.append({"sample": sname, "definition": k, "source": "DES full history",
                              "y": y, "n_runs": len(Dy), "n_countries": Dy["ck"].str[:3].nunique(),
                              "first_minus_later": m, "lo": lo, "hi": hi, "P(first>later)": p,
                              "signal": cn.label(max(p, 1 - p)),
                              "runs": "; ".join(f"{a}{int(b)}" for a, b in zip(Dy["ck"].str[:3], Dy["run"]))})
            # CSES only: first CSES study of a run that is the run's first election, vs later CSES studies
            for y in ["enpp", "enep", "first_seat_share_clean"]:
                pairs = []
                for (ck, run), g in S.groupby(["ck", f"run_{k}"]):
                    g = g.sort_values("year")
                    if int(g["year"].iloc[0]) == int(run) and len(g) >= 2 and \
                            not g[f"censored_{k}"].iloc[0]:
                        later = g[y].iloc[1:].dropna()
                        if pd.notna(g[y].iloc[0]) and len(later):
                            pairs.append({"ck": ck, "first": g[y].iloc[0],
                                          "later_mean": later.mean(), "run": run})
                P_ = pd.DataFrame(pairs)
                if P_.empty:
                    frows.append({"sample": sname, "definition": k, "source": "CSES studies",
                                  "y": y, "n_runs": 0})
                    continue
                P_["diff"] = P_["first"] - P_["later_mean"]
                m, lo, hi, bs = cluster_mean(P_, "diff")
                p = float((bs > 0).mean()) if len(P_) > 1 else np.nan
                frows.append({"sample": sname, "definition": k, "source": "CSES studies", "y": y,
                              "n_runs": len(P_), "n_countries": P_["ck"].nunique(),
                              "first_minus_later": m, "lo": lo, "hi": hi, "P(first>later)": p,
                              "signal": cn.label(max(p, 1 - p)) if len(P_) > 1 else "too few",
                              "runs": "; ".join(f"{a}{int(b)}" for a, b in zip(P_["ck"], P_["run"]))})
    pd.DataFrame(frows).to_csv(OUT / "age_first_vs_later.csv", index=False, float_format="%.4f")

    # ---- Seat Product Model
    sp = allpr.copy()
    sp["S"] = sp["imd_size"].fillna(sp["des_seats"].where(sp["des_seats"] > 0))
    sp["S_source"] = np.where(sp["imd_size"].notna(), "IMD5027", "DES seats")
    sp["MS"] = sp["mag"] * sp["S"]
    sp["spm_enpp"] = sp["MS"] ** (1 / 6)
    sp["spm_s1"] = 100 * sp["MS"] ** (-1 / 8)
    sp["resid_enpp"] = sp["enpp"] - sp["spm_enpp"]
    sp["resid_s1"] = sp["first_seat_share_clean"] - sp["spm_s1"]
    sp["regime"] = sp["des_regime"].map(REGIME).fillna(sp["imd_regime"].map(IMD_REGIME))
    sp["regime_source"] = np.where(sp["des_regime"].isin([0, 1, 2]), "DES regime", "IMD5048")
    both = sp[sp["des_regime"].isin([0, 1, 2]) & sp["imd_regime"].notna()]
    log(f"[spm] DES regime vs IMD5048 agree in "
        f"{int((both['des_regime'].map(REGIME) == both['imd_regime'].map(IMD_REGIME)).sum())} "
        f"of {len(both)}; disagreements: " + "; ".join(
            f"{s} DES {REGIME[int(r.des_regime)]} IMD {IMD_REGIME[int(r.imd_regime)]}"
            for s, r in both.iterrows()
            if REGIME[int(r.des_regime)] != IMD_REGIME[int(r.imd_regime)]))
    raw = pd.read_csv(cn.DES_DIR / "es_data-v5_0.csv", encoding="latin-1", low_memory=False)
    pres = raw[raw["presidential"] == 1].copy()
    pres["date_p"] = pd.to_datetime(pres["date"].str.strip(), format="mixed", errors="coerce")
    pres["country_s"] = pres["country"].str.strip()
    conc, rule = [], []
    for sid, r in sp.iterrows():
        cands = DES_COUNTRY.get(r["ck"], [])
        pc = pres[pres["country_s"].isin(cands)]
        ldate = r["des_date"] if pd.notna(r.get("des_date")) else r["date_p"]
        same = pc[(pc["date_p"] - ldate).abs() <= pd.Timedelta(days=1)]
        before = pc[pc["date_p"] <= ldate + pd.Timedelta(days=1)].sort_values("date_p")
        conc.append(len(same) > 0 if len(pc) else np.nan)
        rule.append(before["preselecrule"].iloc[-1] if len(before) else np.nan)
    sp["concurrent"] = conc
    sp["pres_rule"] = pd.to_numeric(pd.Series(rule, index=sp.index), errors="coerce").map(PRES_RULE)
    chk = sp[sp["regime"] == "presidential"]
    log(f"[spm] presidential elections: DES same-day presidential first round vs IMD1009 = 12 agree in "
        f"{int(((chk['concurrent'] == True) == (chk['election_type'] == 12)).sum())} of {len(chk)}")  # noqa: E712
    sp["restricted"] = sp.index.isin(restricted.index)
    sp[["label", "year", "ck", "restricted", "mag", "S", "S_source", "MS", "comp_tier", "enpp",
        "spm_enpp", "resid_enpp", "first_seat_share_clean", "spm_s1", "resid_s1", "regime",
        "regime_source", "concurrent", "pres_rule", "election_type"]].to_csv(
        OUT / "spm_elections.csv", float_format="%.3f")

    sp["regime_imd"] = sp["imd_regime"].map(IMD_REGIME).fillna(sp["regime"])
    crow, drow = [], []
    samples = []
    for base, S0 in [("restricted", sp[sp["restricted"]]), ("all PR democracies", sp)]:
        samples.append((base, S0, "regime"))
        # DES (Cheibub-Gandhi-Vreeland) codes Switzerland presidential: the Federal Council is
        # not responsible to parliament. Check without it, and with IMD5048's classification.
        samples.append((base + ", Switzerland dropped", S0[S0["ck"] != "CHE"], "regime"))
        samples.append((base + ", IMD5048 regime", S0, "regime_imd"))
    for sname, S, rcol in samples:
        S = S[S["MS"].notna()]
        cells = {"all": S}
        for reg in ["parliamentary", "semi-presidential", "presidential"]:
            cells[reg] = S[S[rcol] == reg]
        P_ = S[S[rcol] == "presidential"]
        cells["presidential, same day as first round"] = P_[P_["concurrent"] == True]  # noqa: E712
        cells["presidential, not same day"] = P_[P_["concurrent"] == False]  # noqa: E712
        cells["presidential, plurality president"] = P_[P_["pres_rule"] == "plurality"]
        cells["presidential, runoff president"] = P_[P_["pres_rule"].str.startswith("runoff", na=False)]
        cells["compensatory tier"] = S[S["comp_tier"] == 1]
        cells["no compensatory tier"] = S[S["comp_tier"] == 0]
        boots = {}
        for cname, C in cells.items():
            for y in ["resid_enpp", "resid_s1"]:
                m, lo, hi, bs = cluster_mean(C, y)
                boots[(cname, y)] = bs
                n_c = C.loc[C[y].notna(), "ck"].nunique()
                crow.append({"sample": sname, "cell": cname, "y": y,
                             "n_elections": int(C[y].notna().sum()), "n_countries": n_c,
                             "mean_resid": m, "lo": lo, "hi": hi,
                             "readable": "yes" if n_c >= 5 else "too few countries to read",
                             "countries": ",".join(sorted(C.loc[C[y].notna(), "ck"].unique()))})
        for a, b in [("presidential", "parliamentary"), ("semi-presidential", "parliamentary"),
                     ("presidential", "semi-presidential"),
                     ("presidential, same day as first round", "presidential, not same day"),
                     ("presidential, plurality president", "presidential, runoff president")]:
            for y in ["resid_enpp", "resid_s1"]:
                ba, bb = boots[(a, y)], boots[(b, y)]
                if len(ba) == 0 or len(bb) == 0:
                    drow.append({"sample": sname, "a": a, "b": b, "y": y, "note": "empty cell"})
                    continue
                d = ba - bb
                p = float((d > 0).mean())
                drow.append({"sample": sname, "a": a, "b": b, "y": y,
                             "diff": np.mean(ba) - np.mean(bb), "lo": np.percentile(d, 2.5),
                             "hi": np.percentile(d, 97.5), "P(a>b)": p,
                             "signal": cn.label(max(p, 1 - p))})
    # ---- DES-wide check (not CSES): every democratic List PR / STV lower-house election 1946-2021,
    # ENP on seats only (DES has no largest-party share). Concurrency and presidential rule from
    # DES presidential rows of the same country.
    W = raw[(raw["presidential"] == 0)].copy()
    for c in ["elecrule", "tier1_avemag", "seats", "enpp", "regime", "bmr_democracy", "year"]:
        W[c] = pd.to_numeric(W[c], errors="coerce")
    W = W[W["elecrule"].isin([9, 10]) & (W["bmr_democracy"] == 1) & (W["year"] >= 1946)
          & (W["tier1_avemag"] > 0) & (W["seats"] > 0) & (W["enpp"] > 0)].copy()
    W["date_p"] = pd.to_datetime(W["date"].str.strip(), format="mixed", errors="coerce")
    W["ck"] = W["country"].str.strip().replace({"Republic of Serbia": "Serbia"})
    W["resid_enpp"] = W["enpp"] - (W["tier1_avemag"] * W["seats"]) ** (1 / 6)
    W["regime_l"] = W["regime"].map(REGIME)
    pres["ck"] = pres["country_s"].replace({"Republic of Serbia": "Serbia"})
    cc, rr_ = [], []
    for _, r in W.iterrows():
        pc = pres[pres["ck"] == r["ck"]]
        same = pc[(pc["date_p"] - r["date_p"]).abs() <= pd.Timedelta(days=1)]
        before = pc[pc["date_p"] <= r["date_p"] + pd.Timedelta(days=1)].sort_values("date_p")
        cc.append(len(same) > 0)
        rr_.append(pd.to_numeric(before["preselecrule"].iloc[-1], errors="coerce") if len(before) else np.nan)
    W["concurrent"] = cc
    W["pres_rule"] = pd.Series(rr_, index=W.index).map(PRES_RULE)
    W.to_csv(OUT / "spm_des_wide.csv", index=False, float_format="%.3f")
    for wname, WW in [("DES-wide, magnitude 4-12", W[W["tier1_avemag"].between(4, 12)]),
                      ("DES-wide, all magnitudes", W)]:
        cells = {r: WW[WW["regime_l"] == r] for r in ["parliamentary", "semi-presidential", "presidential"]}
        PW = WW[WW["regime_l"] == "presidential"]
        cells["presidential, same day as first round"] = PW[PW["concurrent"]]
        cells["presidential, not same day"] = PW[~PW["concurrent"]]
        cells["presidential, plurality president"] = PW[PW["pres_rule"] == "plurality"]
        cells["presidential, runoff president"] = PW[PW["pres_rule"].str.startswith("runoff", na=False)]
        boots = {}
        for cname, C in cells.items():
            m, lo, hi, bs = cluster_mean(C, "resid_enpp")
            boots[cname] = bs
            n_c = C["ck"].nunique()
            crow.append({"sample": wname, "cell": cname, "y": "resid_enpp",
                         "n_elections": len(C), "n_countries": n_c, "mean_resid": m, "lo": lo,
                         "hi": hi, "readable": "yes" if n_c >= 5 else "too few countries to read",
                         "countries": ",".join(sorted(C["ck"].unique()))})
        for a, b in [("presidential", "parliamentary"), ("semi-presidential", "parliamentary"),
                     ("presidential, same day as first round", "presidential, not same day"),
                     ("presidential, plurality president", "presidential, runoff president")]:
            if len(boots[a]) == 0 or len(boots[b]) == 0:
                drow.append({"sample": wname, "a": a, "b": b, "y": "resid_enpp", "note": "empty cell"})
                continue
            d = boots[a] - boots[b]
            p = float((d > 0).mean())
            drow.append({"sample": wname, "a": a, "b": b, "y": "resid_enpp",
                         "diff": np.mean(boots[a]) - np.mean(boots[b]),
                         "lo": np.percentile(d, 2.5), "hi": np.percentile(d, 97.5), "P(a>b)": p,
                         "signal": cn.label(max(p, 1 - p))})
    pd.DataFrame(crow).to_csv(OUT / "spm_cells.csv", index=False, float_format="%.4f")
    pd.DataFrame(drow).to_csv(OUT / "spm_contrasts.csv", index=False, float_format="%.4f")
    (OUT / "age_spm_log.txt").write_text("\n".join(LOG) + "\n")


if __name__ == "__main__":
    main()
