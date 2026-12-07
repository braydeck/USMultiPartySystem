"""Cross-national check: the shape of left-right opinion and party sizes in proportional systems.

Data provenance
---------------
- CSES Integrated Module Dataset (IMD), release of 2024-02-27 (readme.txt in the syntax zip).
  File: polarization/cses/cses_imd_syntax/cses_imd.dat, column positions from cses_imd.dct,
  parsed with polarization/src/build_affpol.parse_dct. 395,797 respondents in 230 election
  studies, election years 1996-2021 (CSES Modules 1-5).
- Bormann and Golder, Democratic Electoral Systems Around the World (DES), version 5.0
  (es_data-v5_0.csv, 2,474 elections 1946-2021), downloaded from
  https://mattgolder.com/files/research/es_data-v50.zip into ./data/des/ on first run.
  Codebook: es_v4_codebook.pdf (variable codes unchanged in v5.0 for the fields used here).
  Used to fill district magnitude and ENP where the IMD has none (all Module 5 studies) and for
  the linked-tier (compensatory) and majority-bonus flags.
- ParlGov was not needed: the IMD carries lower-house seat shares (IMD5002_A-I) for every
  restricted election.

Run:  python3 analysis/theory_checks/cross_national/cross_national.py
      (dip test needs the `diptest` package; set DIPTEST_PATH to a directory holding it if it is
      not installed. Without it the dip columns are left empty.)
Seed: 42 for every bootstrap, resample and jitter.
Outputs (./outputs/): part_a_opinion_shape.csv, part_a_family_summary.csv,
part_b_restricted.csv, part_c_correlations.csv, run_log.txt.
"""
from __future__ import annotations

import io
import os
import re
import sys
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import signal, stats

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO / "polarization" / "src"))
from build_affpol import DAT, DCT, parse_dct  # noqa: E402

if os.environ.get("DIPTEST_PATH"):
    sys.path.insert(0, os.environ["DIPTEST_PATH"])
try:
    import diptest  # type: ignore
except ImportError:  # dip test is optional; peak count is the primary modality check
    diptest = None

OUT = HERE / "outputs"
OUT.mkdir(exist_ok=True)
DES_DIR = HERE / "data" / "des"
DES_URL = "https://mattgolder.com/files/research/es_data-v50.zip"
PART3 = REPO / "polarization" / "cses" / "cses_imd_codebook" / \
    "cses_imd_codebook_part3_parties_coalitions_numerical_codes.txt"

SEED = 42
N_BOOT = 1000          # respondent bootstrap per election (Part A intervals)
N_BOOT_C = 10000       # country-cluster bootstrap (Part C)
MAG_LO, MAG_HI = 4.0, 12.0
FH_FREE = 2.5          # Freedom House average (PR+CL)/2 <= 2.5 is the "Free" band
PEAK_PROM = 0.02       # a peak must rise 2 points of share above the valley next to it
P = list("ABCDEFGHI")

LOG: list[str] = []


def log(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    LOG.append(s)


# --------------------------------------------------------------------------- loading
def load_imd() -> pd.DataFrame:
    cols = (["IMD1004", "IMD1006_NAM", "IMD1008_YEAR", "IMD1009", "IMD1010_2", "IMD1011_1",
             "IMD3006", "IMD5013", "IMD5041_1", "IMD5041_2", "IMD5042_2", "IMD5045_1",
             "IMD5045_2", "IMD5046_1", "IMD5050_1", "IMD5051_1", "IMD5058_1", "IMD5059_1",
             "IMD5027", "IMD5048"]
            + [f"IMD3007_{p}" for p in P] + [f"IMD5000_{p}" for p in P]
            + [f"IMD5001_{p}" for p in P] + [f"IMD5002_{p}" for p in P]
            + [f"IMD5012_{p}" for p in P])
    spans = parse_dct(DCT)
    df = pd.read_fwf(DAT, colspecs=[spans[c] for c in cols], names=cols, dtype=str)
    for c in cols:
        df[c] = df[c].str.strip()
    keep_str = {"IMD1004", "IMD1006_NAM", "IMD1011_1"}
    for c in cols:
        if c not in keep_str:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def load_des() -> pd.DataFrame:
    csv = DES_DIR / "es_data-v5_0.csv"
    if not csv.exists():
        DES_DIR.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(DES_URL, timeout=120) as r:
            z = zipfile.ZipFile(io.BytesIO(r.read()))
        csv.write_bytes(z.read("es_data-v5_0.csv"))
    d = pd.read_csv(csv, encoding="latin-1", low_memory=False)
    d = d[d["presidential"] == 0].copy()
    d["date_p"] = pd.to_datetime(d["date"].str.strip(), format="mixed", errors="coerce")
    for c in ["tier1_avemag", "upperseats", "uppertier", "multi", "multi_linked", "enep", "enpp",
              "elecrule", "legislative_type", "majority_bonus", "bmr_democracy", "seats", "regime",
              "tier1_formula"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    return d


def party_names() -> dict[int, str]:
    names: dict[int, list[str]] = {}
    lines = PART3.read_text(errors="replace").splitlines()
    for i, line in enumerate(lines):
        m = re.match(r"^(\d{6,7})\.\s+(.+?)\s*$", line)
        if m:
            nm = m.group(2)
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            if re.match(r"^ {6,}\S", nxt) and not nxt.strip().startswith("|"):
                nm = nm + " " + nxt.strip()   # name wrapped onto a second line
            nm = re.sub(r"\s*-?\s*SEE [A-Z/ ]*NOTES.*$", "", nm).strip()
            names.setdefault(int(m.group(1)), [])
            if nm not in names[int(m.group(1))]:
                names[int(m.group(1))].append(nm)
    return {k: " / ".join(v) for k, v in names.items()}


DES_NAME = {"Czech Republic/Czechia": ["Czech Republic"], "Republic of Korea": ["South Korea"],
            "Great Britain": ["United Kingdom"], "Russian Federation": ["Russia"],
            "Serbia": ["Serbia", "Republic of Serbia"]}
ELECRULE = {1: "SMDP", 2: "Two-round", 3: "Alternative vote", 4: "Borda", 5: "Block vote",
            6: "Party block vote", 7: "Limited vote", 8: "SNTV", 9: "List PR", 10: "STV",
            11: "Mixed dependent (MMP)", 12: "Mixed independent (parallel)", 13: "Other"}
IMD_FAMILY = {1: "Majoritarian", 2: "Proportional", 3: "Mixed"}
# Seat-data problems found on inspection (not corrected; flagged and dropped in one Part C check)
DATA_FLAGS = {
    "SVN_2011": "IMD seat shares sum to 111%; largest party listed at 47.8% of seats on 28.5% of votes",
    "POL_2019": "IMD seats count PiS alone (40.7%); its United Right list won 51.1%; DES ENPP 2.76 vs IMD 4.41",
    "CHL_2017": "IMD ENPP counts parties (7.68); DES counts coalitions (3.14)",
    "BELF1999": "seat shares are within the region's party system, not national; ENP is national",
    "BELW1999": "seat shares are within the region's party system, not national; ENP is national",
}
# Greece 2009-2019 gave the first party a seat bonus (IMD5041_1 polity note: 40 seats in 2009,
# 50 later); DES majority_bonus marks 2012-2019 but not 2009
BONUS_OVERRIDE = {"GRC_2009": True}
REGION_LABEL = {"BELF": "Belgium-Flanders", "BELW": "Belgium-Wallonia",
                "DEU1": "Germany (sample 1)", "DEU2": "Germany (sample 2)",
                "GRC1": "Greece (Jan)", "GRC2": "Greece (Sep)"}


def match_des(e: pd.DataFrame, des: pd.DataFrame) -> pd.DataFrame:
    """Match each IMD election study to the DES lower-house election nearest its date."""
    rows = []
    for sid, r in e.iterrows():
        cands = DES_NAME.get(r["country"], [r["country"]])
        sub = des[des["country"].str.strip().isin(cands)]
        date = pd.to_datetime(r["date"], errors="coerce")
        hit = None
        if len(sub) and pd.notna(date):
            gap = (sub["date_p"] - date).abs()
            j = gap.idxmin()
            if gap[j] <= pd.Timedelta(days=60):
                hit = sub.loc[j]
        if hit is None and len(sub):
            same = sub[sub["year"] == r["year"]]
            if len(same) == 1:
                hit = same.iloc[0]
        rows.append({"study": sid, **({} if hit is None else {
            "des_id": hit["elec_id"], "des_mag": hit["tier1_avemag"], "des_elecrule": hit["elecrule"],
            "des_legtype": hit["legislative_type"], "des_multi": hit["multi"],
            "des_linked": hit["multi_linked"], "des_upperseats": hit["upperseats"],
            "des_uppertier": hit["uppertier"], "des_bonus": hit["majority_bonus"],
            "des_enep": hit["enep"], "des_enpp": hit["enpp"], "des_bmr": hit["bmr_democracy"],
            "des_seats": hit["seats"], "des_regime": hit["regime"], "des_date": hit["date_p"]})})
    return pd.DataFrame(rows).set_index("study")


# --------------------------------------------------------------------------- Part A helpers
def smooth(p: np.ndarray) -> np.ndarray:
    """[1,2,1]/4 kernel along the last axis, renormalized at the two ends."""
    pad = np.concatenate([np.zeros(p.shape[:-1] + (1,)), p, np.zeros(p.shape[:-1] + (1,))], -1)
    s = 0.25 * pad[..., :-2] + 0.5 * pad[..., 1:-1] + 0.25 * pad[..., 2:]
    s[..., 0] /= 0.75
    s[..., -1] /= 0.75
    return s / s.sum(-1, keepdims=True)


def n_peaks(p: np.ndarray, prom: float = PEAK_PROM, interior_only: bool = False) -> int:
    """Local maxima of an 11-bin share histogram with prominence >= prom. The histogram is
    zero-padded so a heap at 0 or 10 can count as a peak (its prominence is its drop inward)."""
    q = np.concatenate([[0.0], p, [0.0]])
    idx, _ = signal.find_peaks(q, prominence=prom)
    if interior_only:
        idx = idx[(idx > 1) & (idx < 11)]
    return len(idx)


def stats_from_hist(h: np.ndarray) -> dict:
    p = h / h.sum(-1, keepdims=True)
    x = np.arange(11)
    mean = (p * x).sum(-1)
    sd = np.sqrt((p * (x - mean[..., None]) ** 2).sum(-1))
    return {"mean": mean, "sd": sd, "share5": p[..., 5], "left_tail": p[..., :3].sum(-1),
            "right_tail": p[..., 8:].sum(-1), "p": p}


def part_a_election(v: np.ndarray, w: np.ndarray, rng: np.random.Generator) -> dict:
    n = len(v)
    h = np.bincount(v, weights=w, minlength=11)
    pt = stats_from_hist(h)
    idx = rng.integers(0, n, size=(N_BOOT, n))
    flat = (v[idx] + 11 * np.arange(N_BOOT)[:, None]).ravel()
    hb = np.bincount(flat, weights=w[idx].ravel(), minlength=11 * N_BOOT).reshape(N_BOOT, 11)
    bt = stats_from_hist(hb)
    out = {"n_valid": n, "kish_n": w.sum() ** 2 / (w ** 2).sum()}
    for k in ["mean", "sd", "share5", "left_tail", "right_tail"]:
        out[k] = float(pt[k])
        out[k + "_lo"], out[k + "_hi"] = np.percentile(bt[k], [2.5, 97.5])
    ps = smooth(pt["p"])
    out["peaks"] = n_peaks(ps)
    out["peaks_interior"] = n_peaks(ps, interior_only=True)
    out["peaks_raw"] = n_peaks(pt["p"])
    out["peaks_prom1"] = n_peaks(ps, 0.01)
    out["peaks_prom3"] = n_peaks(ps, 0.03)
    bpk = np.array([n_peaks(r) for r in smooth(bt["p"])])
    out["peaks_boot_agree"] = float((bpk == out["peaks"]).mean())
    out["peak_locs"] = ",".join(str(i - 1) for i in signal.find_peaks(
        np.concatenate([[0.0], ps, [0.0]]), prominence=PEAK_PROM)[0])
    if diptest is not None:
        # dip test needs continuous data: weighted resample, then jitter each answer within
        # its bin (uniform +-0.5). One draw at seed 42; the unweighted version is a check.
        rs = rng.choice(v, size=n, replace=True, p=w / w.sum()) + rng.uniform(-0.5, 0.5, n)
        out["dip"], out["dip_p"] = diptest.diptest(rs)
        out["dip_p_unweighted"] = diptest.diptest(v + rng.uniform(-0.5, 0.5, n))[1]
    for i in range(11):
        out[f"pct_{i}"] = float(pt["p"][i])
    return out


# --------------------------------------------------------------------------- Part C helpers
LABELS = [(0.95, "Strong evidence"), (0.90, "Moderate evidence"), (0.80, "Directional"),
          (0.0, "Inconclusive")]


def label(pdir: float) -> str:
    return next(lbl for thr, lbl in LABELS if pdir >= thr)


def corr_boot(df: pd.DataFrame, x: str, y: str, cluster: str, rng) -> dict:
    d = df[[x, y, cluster]].dropna()
    groups = d.groupby(cluster).indices
    keys = list(groups)
    r_p = stats.pearsonr(d[x], d[y])[0]
    r_s = stats.spearmanr(d[x], d[y])[0]
    bp, bs = [], []
    for _ in range(N_BOOT_C):
        pick = rng.choice(len(keys), size=len(keys), replace=True)
        ii = np.concatenate([groups[keys[k]] for k in pick])
        xs, ys = d[x].to_numpy()[ii], d[y].to_numpy()[ii]
        if np.std(xs) == 0 or np.std(ys) == 0:
            continue
        bp.append(np.corrcoef(xs, ys)[0, 1])
        bs.append(stats.spearmanr(xs, ys)[0])
    bp, bs = np.array(bp), np.array(bs)
    p_pos = float((bp > 0).mean())
    pdir = max(p_pos, 1 - p_pos)
    k = len(keys)
    return {"x": x, "y": y, "n_elections": len(d), "n_countries": k,
            "pearson_r": r_p, "r_lo": np.percentile(bp, 2.5), "r_hi": np.percentile(bp, 97.5),
            "spearman_rho": r_s, "rho_lo": np.nanpercentile(bs, 2.5),
            "rho_hi": np.nanpercentile(bs, 97.5), "P(r>0)": p_pos,
            "direction": "positive" if p_pos >= 0.5 else "negative", "signal": label(pdir),
            # what the unit count can resolve: 95% Fisher half-width at r = 0 on the
            # independent units (countries)
            "fisher_halfwidth_countries": float(np.tanh(1.96 / np.sqrt(max(k - 3, 1))))}


def seat_shares(f: pd.Series):
    """Lower-house seat and vote shares of parties A-I for one study's first row."""
    seats = {p: f[f"IMD5002_{p}"] for p in P if f[f"IMD5002_{p}"] <= 100}
    votes = {p: f[f"IMD5001_{p}"] for p in P if f[f"IMD5001_{p}"] <= 100}
    # an alliance member tallied with its alliance's exact seat and vote share is a
    # duplicate of the alliance row (POL_2001: SLD-UP and UP); drop the member
    dup = [q for i, q in enumerate(P) if sum(seats.values()) > 101 and q in seats and any(
        seats.get(o) == seats[q] and votes.get(o) == votes.get(q) and seats[q] > 0
        for o in P[:i])]
    seat_sum_raw = sum(seats.values())
    for q in dup:
        seats.pop(q)
    return seats, votes, dup, seat_sum_raw


def election_frame(df: pd.DataFrame, des: pd.DataFrame) -> pd.DataFrame:
    """One row per IMD election study with macro variables and the DES match."""
    # ---- election-level frame
    first = df.groupby("IMD1004").first()
    e = pd.DataFrame(index=first.index)
    e["country"] = first["IMD1006_NAM"]
    e["label"] = [REGION_LABEL.get(s[:4], c) for s, c in zip(e.index, e["country"])]
    e["year"] = first["IMD1008_YEAR"].astype(int)
    e["date"] = first["IMD1011_1"]
    e["election_type"] = first["IMD1009"]
    e["imd_family"] = first["IMD5013"].map(IMD_FAMILY)
    e["imd_tiers"] = first["IMD5041_1"].where(first["IMD5041_1"].between(1, 3))
    e["imd_linked"] = first["IMD5041_2"].where(first["IMD5041_2"].isin([0, 1]))
    e["imd_mag"] = first["IMD5045_1"].where(first["IMD5045_1"] < 900)
    e["imd_transferable"] = first["IMD5046_1"].where(first["IMD5046_1"].isin([0, 1]))
    e["fh"] = first["IMD5050_1"].where(first["IMD5050_1"] <= 7)
    e["polity"] = first["IMD5051_1"].where(first["IMD5051_1"].between(-10, 10))
    e["imd_enep"] = first["IMD5058_1"].where(first["IMD5058_1"] < 150)
    e["imd_enpp"] = first["IMD5059_1"].where(first["IMD5059_1"] < 150)
    e["imd_size"] = first["IMD5027"].where(first["IMD5027"].between(1, 5000))
    e["imd_regime"] = first["IMD5048"].where(first["IMD5048"].isin([1, 2, 3]))
    const = df.groupby("IMD1004")[["IMD5045_1", "IMD5013", "IMD5002_A", "IMD5059_1"]].nunique()
    log(f"[check] macro variables constant within every study: {bool((const <= 1).all().all())}")

    m = match_des(e, des)
    e = e.join(m)
    log(f"[des] matched {e['des_id'].notna().sum()} of {len(e)} studies to a DES lower-house "
        f"election; unmatched: {sorted(e.index[e['des_id'].isna()])}")
    e["des_mag"] = e["des_mag"].where(e["des_mag"] > 0)
    e["des_elecrule_label"] = e["des_elecrule"].map(ELECRULE)

    # magnitude: IMD first, DES where the IMD has none
    e["mag"] = e["imd_mag"].fillna(e["des_mag"])
    e["mag_source"] = np.where(e["imd_mag"].notna(), "IMD5045_1",
                               np.where(e["des_mag"].notna(), "DES tier1_avemag", "none"))
    both = e[e["imd_mag"].notna() & e["des_mag"].notna()]
    dis = both[(both["imd_mag"] - both["des_mag"]).abs() > 0.5]
    log(f"[mag] IMD vs DES lowest-tier magnitude, {len(both)} studies with both; differ by >0.5 "
        f"seats in {len(dis)}: " + "; ".join(f"{s} IMD {r.imd_mag} DES {r.des_mag}"
                                            for s, r in dis.iterrows()))

    # family: IMD5013, DES legislative_type where IMD missing
    e["family"] = e["imd_family"].fillna(e["des_legtype"].map(IMD_FAMILY))
    # democracy: Freedom House average <= 2.5; Polity >= 6 where FH missing
    e["democracy"] = np.where(e["fh"].notna(), e["fh"] <= FH_FREE, e["polity"] >= 6)
    dd = e[e["des_bmr"].notna()]
    log(f"[democracy] FH<=2.5 rule vs DES bmr_democracy disagree in "
        f"{int((dd['democracy'] != (dd['des_bmr'] == 1)).sum())} of {len(dd)} matched studies: "
        f"{sorted(dd.index[dd['democracy'] != (dd['des_bmr'] == 1)])}")

    # compensatory tier: DES linked upper tier (multi_linked == 1); IMD5041_2 as a check
    e["comp_tier"] = np.where(e["des_linked"].notna(), e["des_linked"] == 1,
                              np.where(e["imd_linked"].notna(),
                                       (e["imd_linked"] == 1) & (e["imd_tiers"] >= 2), np.nan))
    e["comp_source"] = np.where(e["des_linked"].notna(), "DES multi_linked",
                                np.where(e["imd_linked"].notna(), "IMD5041_2", "none"))
    chk = e[e["des_linked"].notna() & e["imd_linked"].notna()]
    log(f"[tier] DES multi_linked vs IMD5041_2 agree in "
        f"{int(((chk['des_linked'] == 1) == (chk['imd_linked'] == 1)).sum())} of {len(chk)}")
    return e


# --------------------------------------------------------------------------- main
def main():
    rng = np.random.default_rng(SEED)
    df = load_imd()
    log(f"[imd] {len(df):,} respondents, {df['IMD1004'].nunique()} election studies, "
        f"years {int(df['IMD1008_YEAR'].min())}-{int(df['IMD1008_YEAR'].max())}")

    # ---- respondent-level cleaning
    lr = df["IMD3006"]
    df["lr"] = lr.where(lr.between(0, 10))
    w = df["IMD1010_2"]
    log(f"[weights] IMD1010_2 (demographic election-study weight): {int((w == 0).sum())} zero "
        f"weights kept as zero (dropped from weighted stats), {int(w.isna().sum())} missing -> 1")
    df["w"] = w.fillna(1.0)
    miss = lr.map({95: "95 never heard", 97: "97 refused", 98: "98 don't know", 99: "99 missing"})
    log("[lr] self-placement codes outside 0-10:", miss.value_counts().to_dict())

    des = load_des()
    e = election_frame(df, des)

    # ---- Part A
    rows = []
    for sid, g in df.groupby("IMD1004"):
        g = g[g["lr"].notna() & (g["w"] > 0)]
        r = {"study": sid, "n_total": int((df["IMD1004"] == sid).sum())}
        if len(g) >= 100:
            r.update(part_a_election(g["lr"].to_numpy(int), g["w"].to_numpy(float), rng))
        rows.append(r)
    a = pd.DataFrame(rows).set_index("study")
    a["pct_missing_lr"] = 1 - a["n_valid"] / a["n_total"]
    A = e[["label", "year", "family", "des_elecrule_label", "democracy", "mag", "mag_source",
           "comp_tier", "election_type"]].join(a)
    A.to_csv(OUT / "part_a_opinion_shape.csv", float_format="%.4f")
    log(f"[A] {A['n_valid'].notna().sum()} studies with >=100 valid self-placements; "
        f"skipped: {sorted(A.index[A['n_valid'].isna()])}")
    hi_miss = A[A["pct_missing_lr"] > 0.25]
    log("[A] studies with >25% missing self-placement: " + "; ".join(
        f"{s} {v:.0%}" for s, v in hi_miss["pct_missing_lr"].items()))

    # family summary (bootstrap over studies for the median, seed 42)
    def fam_summary(sub: pd.DataFrame, name: str) -> dict:
        sub = sub[sub["n_valid"].notna()]
        o = {"group": name, "n_studies": len(sub), "n_countries": len({i[:3] for i in sub.index})}
        for k in ["sd", "share5", "left_tail", "right_tail"]:
            vals = sub[k].to_numpy()
            bm = np.median(rng.choice(vals, size=(5000, len(vals))), axis=1)
            o[f"{k}_median"] = np.median(vals)
            o[f"{k}_lo"], o[f"{k}_hi"] = np.percentile(bm, [2.5, 97.5])
            o[f"{k}_q25"], o[f"{k}_q75"] = np.percentile(vals, [25, 75])
        for c in [1, 2, 3]:
            o[f"peaks_eq{c}"] = int((sub["peaks"] == c).sum())
        o["peaks_ge4"] = int((sub["peaks"] >= 4).sum())
        o["interior_peaks_eq1"] = int((sub["peaks_interior"] == 1).sum())
        if "dip_p" in sub:
            o["dip_p_lt05"] = int((sub["dip_p"] < 0.05).sum())
        return o

    fam_rows = []
    for dem in [True, None]:
        base = A if dem is None else A[A["democracy"] == True]  # noqa: E712
        tag = "all studies" if dem is None else "democracies"
        for fam in ["Proportional", "Mixed", "Majoritarian"]:
            fam_rows.append(fam_summary(base[base["family"] == fam], f"{fam} ({tag})"))
    fam_rows.append(fam_summary(A[A.index.str.startswith("USA")], "United States (all CSES waves)"))
    F = pd.DataFrame(fam_rows)
    F.to_csv(OUT / "part_a_family_summary.csv", index=False, float_format="%.4f")

    # PR vs majoritarian, democracies: P(PR median > majoritarian median)
    dem = A[(A["democracy"] == True) & A["n_valid"].notna()]  # noqa: E712
    cmp_rows = []
    dem = dem.assign(country_key=[s[:3] for s in dem.index])

    def cluster_medians(sub: pd.DataFrame, k: str, reps: int = 5000) -> np.ndarray:
        # resample countries, not elections: repeated elections in one country are not
        # independent draws
        g = [grp[k].to_numpy() for _, grp in sub.groupby("country_key")]
        out = np.empty(reps)
        for i in range(reps):
            pick = rng.integers(0, len(g), len(g))
            out[i] = np.median(np.concatenate([g[j] for j in pick]))
        return out

    for k in ["sd", "share5", "left_tail", "right_tail"]:
        prs = dem[dem["family"] == "Proportional"]
        mjs = dem[dem["family"] == "Majoritarian"]
        d = cluster_medians(prs, k) - cluster_medians(mjs, k)
        pg = float((d > 0).mean())
        cmp_rows.append({"stat": k, "pr_minus_maj_median": prs[k].median() - mjs[k].median(),
                         "lo": np.percentile(d, 2.5), "hi": np.percentile(d, 97.5),
                         "P(PR>Maj)": pg, "signal": label(max(pg, 1 - pg)),
                         "n_pr": len(prs), "n_pr_countries": prs["country_key"].nunique(),
                         "n_maj": len(mjs), "n_maj_countries": mjs["country_key"].nunique()})
    pd.DataFrame(cmp_rows).to_csv(OUT / "part_a_pr_vs_majoritarian.csv", index=False,
                                  float_format="%.4f")

    # ---- Part B
    names = party_names()
    restricted = e[(e["family"] == "Proportional") & (e["democracy"] == True)  # noqa: E712
                   & e["mag"].between(MAG_LO, MAG_HI) & e["election_type"].isin([10, 12, 13])]
    log(f"[B] restricted: {len(restricted)} studies, {restricted['label'].nunique()} polities")
    near = e[(e["family"] == "Proportional") & (e["democracy"] == True)  # noqa: E712
             & (e["mag"].between(3, 4, inclusive="left") | e["mag"].between(12, 14, inclusive="right"))]
    log("[B] near misses (magnitude 3-4 or 12-14): " + "; ".join(
        f"{s} {r.mag:.2f}" for s, r in near.iterrows()))
    brows = []
    for sid, r in restricted.iterrows():
        g = df[df["IMD1004"] == sid]
        f = g.iloc[0]
        seats, votes, dup, seat_sum_raw = seat_shares(f)
        order = sorted(seats, key=lambda p: -seats[p])
        gv = g[g["lr"].notna() & (g["w"] > 0)]
        mv = np.average(gv["lr"], weights=gv["w"])
        o = {"study": sid, "label": r["label"], "year": r["year"], "mag": r["mag"],
             "mag_source": r["mag_source"], "comp_tier": r["comp_tier"],
             "comp_source": r["comp_source"], "majority_bonus": BONUS_OVERRIDE.get(sid, r["des_bonus"] == 1),
             "elecrule": r["des_elecrule_label"],
             "enep": r["imd_enep"] if pd.notna(r["imd_enep"]) else r["des_enep"],
             "enpp": r["imd_enpp"] if pd.notna(r["imd_enpp"]) else r["des_enpp"],
             "enp_source": "IMD5058_1/5059_1" if pd.notna(r["imd_enpp"]) else "DES enep/enpp",
             "des_enep": r["des_enep"], "des_enpp": r["des_enpp"],
             "seat_sum_AtoI": seat_sum_raw, "dropped_duplicate": ",".join(dup),
             "data_flag": DATA_FLAGS.get(sid, ""), "mean_voter_lr": mv, "n_lr": len(gv)}
        for rank, p in zip(["first", "second"], order[:2]):
            code = int(f[f"IMD5000_{p}"])
            xp = f[f"IMD5012_{p}"]
            rp = g[f"IMD3007_{p}"].where(g[f"IMD3007_{p}"].between(0, 10))
            ok = rp.notna() & (g["w"] > 0)
            rmean = np.average(rp[ok], weights=g["w"][ok]) if ok.sum() else np.nan
            if ok.sum() > 1:
                ww = g["w"][ok].to_numpy()
                kish = ww.sum() ** 2 / (ww ** 2).sum()
                sd = np.sqrt(np.average((rp[ok] - rmean) ** 2, weights=ww))
                se = sd / np.sqrt(kish)
            else:
                se = np.nan
            o.update({f"{rank}_party": names.get(code, str(code)), f"{rank}_letter": p,
                      f"{rank}_seat_share": seats[p], f"{rank}_vote_share": votes.get(p, np.nan),
                      f"{rank}_expert_lr": xp if xp <= 10 else np.nan,
                      f"{rank}_resp_lr": rmean, f"{rank}_resp_lr_lo": rmean - 1.96 * se,
                      f"{rank}_resp_lr_hi": rmean + 1.96 * se, f"{rank}_resp_n": int(ok.sum())})
            o[f"{rank}_expert_minus_voter"] = o[f"{rank}_expert_lr"] - mv
            o[f"{rank}_resp_minus_voter"] = rmean - mv
        brows.append(o)
    B = pd.DataFrame(brows).set_index("study")
    B = B.join(A[["sd", "sd_lo", "sd_hi", "share5", "left_tail", "right_tail", "peaks",
                  "peaks_interior", "peaks_raw", "peaks_prom1", "peaks_prom3", "peaks_boot_agree"]
                 + (["dip_p"] if "dip_p" in A else [])])
    B.to_csv(OUT / "part_b_restricted.csv", float_format="%.4f")
    over = B[B["seat_sum_AtoI"] > 101]
    log("[B] seat shares A-I sum >101% (alliance and member parties both listed): " +
        "; ".join(f"{s} {v:.1f}" for s, v in over["seat_sum_AtoI"].items()))
    enp_gap = B[(B["enpp"] - B["des_enpp"]).abs() > 0.3]
    log("[B] IMD vs DES ENPP differ by >0.3: " + "; ".join(
        f"{s} IMD {r.enpp:.2f} DES {r.des_enpp:.2f}" for s, r in enp_gap.iterrows()))

    # ---- Part C
    B["country_key"] = [s[:3] for s in B.index]
    crow = []
    specs = [("main", B)]
    specs.append(("Belgium 1999 Flanders sample only", B[B.index != "BELW1999"]))
    specs.append(("flagged seat data excluded", B[B["data_flag"] == ""]))
    specs.append(("no compensatory tier", B[B["comp_tier"] == False]))  # noqa: E712
    specs.append(("compensatory tier only", B[B["comp_tier"] == True]))  # noqa: E712
    cm = B.groupby("country_key")[["sd", "peaks", "enpp", "enep", "first_seat_share",
                                   "share5"]].mean().reset_index()
    for name, sub in specs:
        for x in ["sd", "peaks", "share5"]:
            for y in ["enpp", "enep", "first_seat_share"]:
                crow.append({"sample": name, **corr_boot(sub, x, y, "country_key", rng)})
    for x in ["sd", "peaks", "share5"]:
        for y in ["enpp", "enep", "first_seat_share"]:
            crow.append({"sample": "country means", **corr_boot(cm, x, y, "country_key", rng)})
    C = pd.DataFrame(crow)
    C.to_csv(OUT / "part_c_correlations.csv", index=False, float_format="%.4f")
    (OUT / "run_log.txt").write_text("\n".join(LOG) + "\n")


if __name__ == "__main__":
    main()
