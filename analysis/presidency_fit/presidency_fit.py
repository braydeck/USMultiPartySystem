#!/usr/bin/env python3
"""
presidency_fit.py
-----------------
How close each party sits to the voters' own orders: the turnout-weighted mean place (1 = the voter's own
party, 9 = last choice) that voters nationwide give each of the nine parties, at every turnout stop. The
Presidency tab's rule table looks up the live winner's party at the live stop
(viz/src/components/presidency/PresidencyRuleTable.tsx), so the president's fit follows the settings bar.

Data provenance
  Respondents  data/processed/efa_factor_scores.csv + typology_cluster_assignments.csv +
               turnout_propensity.csv, row-aligned by caseid (asserted). CES 2024, 49,431 respondents,
               DC's 128 included (DC keeps its electors whatever the app's DC toggle says).
  Ballots      pipeline/hybrid_ballots.party_order (own party first by posterior, the rest by pooled
               Mahalanobis distance), the same full order of nine the Senate fit uses.
  Weights      commonpostweight x the stop's turnout multiplier, t + lambda(1 - t) with t the cluster's
               validated 2024 turnout (pipeline/pure_only/turnout_weights.py), lambda = stop / 100.
Nothing random; seed 42 is set for convention.

Output: viz/src/data/presidencyFit.json, {stops: {"0": {party: mean place}, ...}}.
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

np.random.seed(42)
BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE / "pipeline"))
from hybrid_ballots import party_order, FACTOR_COLS  # noqa: E402
from party_codes import CLUSTER_TO_PARTY, LEFT_RIGHT  # noqa: E402

PROCESSED = BASE / "data" / "processed"
STOPS = (0, 5, 10, 15, 20, 25, 30)


def main():
    eff = pd.read_csv(PROCESSED / "efa_factor_scores.csv")
    typ = pd.read_csv(PROCESSED / "typology_cluster_assignments.csv")
    tp = pd.read_csv(PROCESSED / "turnout_propensity.csv")
    assert (eff.caseid.values == typ.caseid.values).all() and (tp.caseid.values == eff.caseid.values).all()
    n = len(eff)
    cpw = eff.commonpostweight.to_numpy(float)
    t = tp["turnout_cluster"].to_numpy(float)
    P = typ[[f"prob_cluster_{k}" for k in range(10)]].to_numpy(float)

    order = party_order(P, eff[FACTOR_COLS].to_numpy(float), cpw)
    assert (order[:, 0] == typ.cluster.to_numpy()).all()
    live = sorted(CLUSTER_TO_PARTY)
    assert not np.isin(order[:, :9], [k for k in range(10) if k not in CLUSTER_TO_PARTY]).any()
    pos = {}
    for k in live:
        pos[CLUSTER_TO_PARTY[k]] = (order[:, :9] == k).argmax(axis=1) + 1
        assert (order[:, :9] == k).any(axis=1).all()

    stops = {}
    for s in STOPS:
        w = cpw * (t + (s / 100) * (1 - t))
        stops[str(s)] = {p: round(float(np.average(pos[p], weights=w)), 3) for p in LEFT_RIGHT}
    out = {"provenance": "analysis/presidency_fit/presidency_fit.py: turnout-weighted mean place of each party among all "
                         "nine on voters' hybrid ballots (1 own party, 9 last), all 49,431 respondents including DC",
           "partyAtRandom": 5, "stops": stops}
    path = BASE / "viz" / "src" / "data" / "presidencyFit.json"
    path.write_text(json.dumps(out, indent=1) + "\n")
    print(f"respondents {n:,}; wrote {path}")
    print(pd.DataFrame(stops).to_string())


if __name__ == "__main__":
    main()
