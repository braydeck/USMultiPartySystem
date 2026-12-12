"""Size the one-vote MMP dilemma: voters whose first-choice party cannot win their district.

Data: analysis/house_rule_cards/mmp_districts.csv (mmp_districts.py; turnout stop 5%, DC dropped,
435 real 119th-Congress districts). Allocation: pipeline/build_house_mmp.sainte_lague, the payload's own
top-off rule. Deterministic; no random draws (seed 42 by convention, unused).

The "defect" scenario is a bound, not a prediction: every dilemma voter (first choice third or lower,
ranks the runner-up above the winner) votes for the runner-up at once. Under one vote the switch
moves their vote in the district race and in the state top-off together.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline"))
from build_house_mmp import sainte_lague  # noqa: E402

d = pd.read_csv(ROOT / "analysis/house_rule_cards/mmp_districts.csv")
d = d[~d.is_dc].copy()
d["key"] = d.state_fips.astype(str) + "-" + d.district.astype(str)
D = d.groupby("key").first()
T = D.district_total_votes.sum()
p2c = d.drop_duplicates("cluster").set_index("party").cluster.to_dict()

third = d[d["rank"] >= 3]
print(f"First choice third or lower in own district: {third.votes.sum() / T * 100:.1f}% of voters")
by_party = third.groupby("party").votes.sum() / d.groupby("party").votes.sum() * 100
print("  by party, % of that party's voters:", by_party.round(1).sort_values().to_dict())
print(f"Also rank the runner-up above the winner: {D.district_dilemma_votes.sum() / T * 100:.1f}% of voters")

win = d[d.winner].set_index("key").votes.reindex(D.index)
run = d[d["rank"] == 2].set_index("key").votes.reindex(D.index)
flip = D.district_dilemma_votes > (win - run)
print(f"Districts whose dilemma voters outnumber the winner's margin: {flip.sum()} of {len(D)}")


def national(map_name: str, defect: bool) -> dict:
    nat = np.zeros(10, int)
    for _, g in d.groupby("state_fips"):
        V, dist = np.zeros(10), np.zeros(10, int)
        for _, h in g.groupby("key"):
            v = np.zeros(10)
            for r in h.itertuples():
                v[r.cluster] += r.votes
            if defect:
                rc = p2c[h.district_runner_up.iloc[0]]
                for r in h[h["rank"] >= 3].itertuples():
                    v[r.cluster] -= r.party_dilemma_votes
                    v[rc] += r.party_dilemma_votes
            V += v
            dist[int(v.argmax())] += 1
        S = int(g[f"state_total_seats_{map_name}"].iloc[0])
        nat += dist + sainte_lague(V, S - int(dist.sum()), dist)
    return {p: int(nat[c]) for p, c in p2c.items()}


for m in ("double", "triple"):
    t = pd.DataFrame({"sincere": national(m, False), "all dilemma voters defect": national(m, True)})
    t["change"] = t.iloc[:, 1] - t.iloc[:, 0]
    print(f"\n{m} map, {t.sincere.sum()} seats\n{t.sort_values('sincere').T.to_string()}")
