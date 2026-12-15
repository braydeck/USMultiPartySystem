"""Age and news-interest profile of scored vs not-scored CES 2024 respondents.

Source: data/raw/2024 CES Base/CCES24_Common_OUTPUT_vv_topost_final.dta (60,000 rows, CES 2024 common content,
fielded fall 2024) and data/processed/efa_factor_scores.csv (49,431 rows). "Scored" = caseid is in the factor-scores
file. Age = 2024 - birthyr. Engaged = newsint == 1 ("Most of the time"); denominator = rows with newsint non-missing
(includes code 7 "Don't know"). Weights: scored rows use commonpostweight, not-scored and full rows use commonweight
(not-scored rows have no post weight). A second weighted column puts scored on commonweight for like-for-like.
Deterministic, no randomness. Run: python3 analysis/about/returner_profile.py
"""
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DTA = ROOT / "data/raw/2024 CES Base/CCES24_Common_OUTPUT_vv_topost_final.dta"
SCORES = ROOT / "data/processed/efa_factor_scores.csv"

d = pd.read_stata(DTA, columns=["caseid", "birthyr", "newsint", "tookpost", "commonweight", "commonpostweight"],
                  convert_categoricals=False)
ids = set(pd.read_csv(SCORES, usecols=["caseid"]).caseid.astype("int64"))
d["caseid"] = d.caseid.astype("int64")
d["scored"] = d.caseid.isin(ids)
d["age"] = 2024 - d.birthyr
d["engaged"] = np.where(d.newsint.isna(), np.nan, (d.newsint == 1).astype(float))

print("rows", len(d), "scored", int(d.scored.sum()), "scored ids found", len(ids), "dup caseid", int(d.caseid.duplicated().sum()))
print("tookpost=Yes among scored:", int((d[d.scored].tookpost == 2).sum()), "| tookpost=Yes overall:", int((d.tookpost == 2).sum()))
print("scored with missing commonpostweight:", int(d[d.scored].commonpostweight.isna().sum()),
      "| not-scored with commonpostweight present:", int(d[~d.scored].commonpostweight.notna().sum()))
print("missing birthyr:", int(d.birthyr.isna().sum()), "age range", d.age.min(), d.age.max())
print("newsint codes:", d.newsint.value_counts(dropna=False).sort_index().to_dict())

def wmean(x, w): return float(np.average(x, weights=w))
def wmedian(x, w):
    o = np.argsort(x.values); x = x.values[o]; w = w.values[o]
    return float(x[np.searchsorted(np.cumsum(w), w.sum() / 2)])

groups = {"scored": d[d.scored], "not_scored": d[~d.scored], "full": d}
rows = []
for g, s in groups.items():
    wcol = "commonpostweight" if g == "scored" else "commonweight"
    sw = s.dropna(subset=[wcol])
    sn = s.dropna(subset=["engaged"]); swn = sn.dropna(subset=[wcol])
    r = dict(group=g, n=len(s), weight_used=wcol, n_weighted=len(sw),
             age_mean=s.age.mean(), age_median=s.age.median(),
             age_mean_w=wmean(sw.age, sw[wcol]), age_median_w=wmedian(sw.age, sw[wcol]),
             newsint_missing=int(s.newsint.isna().sum()), newsint_n=len(sn),
             engaged_share=sn.engaged.mean(), engaged_share_w=wmean(swn.engaged, swn[wcol]))
    if g == "scored":
        sc = sn
        r.update(age_mean_w_commonweight=wmean(s.age, s.commonweight), age_median_w_commonweight=wmedian(s.age, s.commonweight),
                 engaged_share_w_commonweight=wmean(sc.engaged, sc.commonweight))
    rows.append(r)
t = pd.DataFrame(rows).set_index("group")
m = ["age_mean", "age_median", "age_mean_w", "age_median_w", "engaged_share", "engaged_share_w"]
diff = pd.DataFrame({
    "scored_minus_not_scored": t.loc["scored", m].astype(float) - t.loc["not_scored", m].astype(float),
    "scored_minus_full": t.loc["scored", m].astype(float) - t.loc["full", m].astype(float)})
t.to_csv(Path(__file__).with_name("returner_profile.csv"))
with open(Path(__file__).with_name("returner_profile.csv"), "a") as f:
    f.write("\n"); diff.to_csv(f)
pd.set_option("display.width", 200)
print(t.T.round(3)); print(diff.round(3))
