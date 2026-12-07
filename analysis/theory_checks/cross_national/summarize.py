"""Summaries of the restricted proportional elections for RESULTS.md.

Reads outputs/part_b_restricted.csv written by cross_national.py (CSES IMD 2024-02-27 release
plus DES v5.0; 67 lower-house elections 1996-2019 in 20 countries). Seed 42.
Writes outputs/part_b_summary.csv and outputs/part_b_table.md.

Run after cross_national.py:  python3 analysis/theory_checks/cross_national/summarize.py
"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

OUT = Path(__file__).resolve().parent / "outputs"
rng = np.random.default_rng(42)
B = pd.read_csv(OUT / "part_b_restricted.csv", index_col=0)
B["country_key"] = [s[:3] for s in B.index]
B["data_flag"] = B["data_flag"].fillna("")


def cluster_median(col: str, sub: pd.DataFrame, reps: int = 5000):
    g = [grp[col].dropna().to_numpy() for _, grp in sub.groupby("country_key")]
    meds = [np.median(np.concatenate([g[j] for j in rng.integers(0, len(g), len(g))]))
            for _ in range(reps)]
    return np.median(sub[col].dropna()), *np.percentile(meds, [2.5, 97.5])


def beta(k, n):
    return stats.beta.median(k + 1, n - k + 1), stats.beta.ppf(.025, k + 1, n - k + 1), \
        stats.beta.ppf(.975, k + 1, n - k + 1)


rows = []
for name, sub in [("all restricted", B), ("flagged seat data excluded", B[B["data_flag"] == ""])]:
    B_ = sub
    for col in ["enep", "enpp", "first_seat_share", "second_seat_share", "sd", "share5",
                "first_expert_minus_voter", "first_resp_minus_voter"]:
        med, lo, hi = cluster_median(col, B_)
        rows.append({"sample": name, "stat": f"median {col}", "value": med, "lo": lo, "hi": hi,
                     "n_elections": int(B_[col].notna().sum()),
                     "n_countries": B_.loc[B_[col].notna(), "country_key"].nunique()})
    for col in ["first_expert_minus_voter", "first_resp_minus_voter"]:
        med, lo, hi = cluster_median("abs", B_.assign(abs=B_[col].abs()))
        rows.append({"sample": name, "stat": f"median |{col}|", "value": med, "lo": lo, "hi": hi,
                     "n_elections": int(B_[col].notna().sum()),
                     "n_countries": B_.loc[B_[col].notna(), "country_key"].nunique()})
    n = len(B_)
    for label, mask in [("ENPP >= 5.5", B_["enpp"] >= 5.5),
                        ("largest seat share <= 25%", B_["first_seat_share"] <= 25),
                        ("ENPP >= 5.5 and largest <= 25%",
                         (B_["enpp"] >= 5.5) & (B_["first_seat_share"] <= 25)),
                        ("one smoothed peak", B_["peaks"] == 1)]:
        k = int(mask.sum())
        med, lo, hi = beta(k, n)
        rows.append({"sample": name, "stat": f"share {label}", "value": k / n, "lo": lo, "hi": hi,
                     "k": k, "n_elections": n,
                     "n_countries": B_.loc[mask, "country_key"].nunique()})
S = pd.DataFrame(rows)
S.to_csv(OUT / "part_b_summary.csv", index=False, float_format="%.4f")
print(S.round(3).to_string())

# markdown table for RESULTS.md
yn = {1.0: "yes", 0.0: "no"}
lines = ["| Country | Year | Mean M | Comp. tier | ENP votes | ENP seats | Largest seats % | "
         "Largest party | Expert L-R (voter mean) | Resp. L-R |",
         "|---|---|---|---|---|---|---|---|---|---|"]
for sid, r in B.sort_values(["label", "year"]).iterrows():
    tier = yn.get(r["comp_tier"], "unknown")
    if r["majority_bonus"]:
        tier += ", bonus"
    xp = "n/a" if pd.isna(r["first_expert_lr"]) else f"{r['first_expert_lr']:.0f}"
    flag = " (flag)" if r["data_flag"] else ""
    name = r["first_party"] if len(r["first_party"]) <= 45 else r["first_party"][:42] + "..."
    lines.append(f"| {r['label']} | {r['year']}{' Jan' if sid == 'GRC12015' else ''}"
                 f"{' Sep' if sid == 'GRC22015' else ''} | {r['mag']:.2f} | {tier} | "
                 f"{r['enep']:.2f} | {r['enpp']:.2f} | {r['first_seat_share']:.1f}{flag} | {name} | "
                 f"{xp} ({r['mean_voter_lr']:.2f}) | {r['first_resp_lr']:.2f} |")
(OUT / "part_b_table.md").write_text("\n".join(lines) + "\n")
