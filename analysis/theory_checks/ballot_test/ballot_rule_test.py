"""Which ballot rule best predicts how real voters rate real parties?

Data provenance
---------------
Source : EES 2019 Voter Study, GESIS ZA7581 v2.0.1 (data/ZA7581_v2-0-1.dta, gitignored).
n      : 26,538 respondents, 28 EU member states (~1,000 each; Cyprus, Luxembourg, Malta ~500).
Dates  : fieldwork immediately after the 23-26 May 2019 European Parliament election.
Outcome: q10_1..q10_10, propensity to vote (PTV, 0-10) for national parties in slots 1..10.

Party-slot mapping (default: official with the Slovak Smer/SaS codes swapped back)
---------------------------------------------------------------------------------
Official: data/ZA7581_cp.csv (GESIS party appendix) gives, per country (and Belgian region),
each party's Q10 PTV slot (= its Q13/Q24 slot) and its unified party code, which equals the PTV
slot in every row. A respondent's national-vote party is therefore the slot named by their own
Q9n (unified code) when that slot is a single-party Q10 slot in the appendix. The appendix's own
Q9 column is NOT used as the join key: it disagrees with the released data's Q9 codes in Hungary
(off by one) and has a typo in Bulgaria (Volya listed as 304). Two appendix slots are composites
(Poland slot 8 = mean of slots 1-3, Romania slot 9 = mean of slots 2 and 8) and are skipped.
The appendix lists Croatia as 1119; the data use 1191. Greek slots 6-7 are listed in the appendix
but their PTV was never asked (every respondent coded 96), so they are dropped.
Default "official_SK_fix" corrects one appendix/Q9n error: Slovak Q9 2505 goes to slot 4 (Smer)
and 2509 to slot 5 (SaS). Q9n and the appendix have them the other way round, but the released Q9
labels (2505 = SMER), the voters' PTVs (2505 voters: slot 4 6.96, slot 5 1.71; 2509 voters: 0.89,
7.24), their Q11 self-placement (3.77 vs 6.24) and the slots' q13 placements (slot 4 3.39,
slot 5 5.79) all put 2505 on Smer. Check run "official_as_given" uses Q9n unchanged.
"derived": the earlier data-derived mapping. For every party with >= 10 national voters,
lift[p, s] = mean PTV for slot s among p's voters minus among everyone else; a Hungarian
assignment maximises total lift; accepted when p's voters rate that slot higher than any other
party's voters do and lift >= 2.0 ("derived_strict" also requires it to be their top slot).
Belgium has two party systems sharing the same 7 slots, so Flemish- and French-language
respondents (meta_lang_be; appendix Region Flanders / Wallonia) are separate electorates.

Rules (score per respondent x party; higher = ranked higher)
-----------------------------------------------------------
A log pi_k + log N(x | mu_k, Sigma_k)       (current simulation rule)
B log N(x | mu_k, Sigma_k)                  (equal prior)
C 0.5 log pi_k + log N(x | mu_k, Sigma_k)   (tempered)
D -Mahalanobis(x, mu_k; pooled within-party covariance)
E -Euclidean(x, mu_k) on within-country standardised x
F -Euclidean((Q11, Q23), (mean q13_k, mean q24_k))   (external placement, not vote-derived)
mu, Sigma, pi, and the F placements come from the other fold (2-fold cross-fitting, seed 42).
Sigma_k is shrunk toward the pooled within-party covariance:
Sigma_k = (n_k S_k + nu S_pool) / (n_k + nu), n_k = Kish effective n of the party's training voters.

Run: python3 ballot_rule_test.py            (writes outputs/)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyreadstat
from scipy.optimize import linear_sum_assignment
from scipy.stats import norm, rankdata

SEED = 42
HERE = Path(__file__).resolve().parent
DATA = HERE / "data" / "ZA7581_v2-0-1.dta"
PARTY_APPENDIX = HERE / "data" / "ZA7581_cp.csv"
OUT = HERE / "outputs"
OUT.mkdir(exist_ok=True)

Q10 = [f"q10_{i}" for i in range(1, 11)]
Q13 = [f"q13_{i}" for i in range(1, 10)]
Q24 = [f"q24_{i}" for i in range(1, 10)]
X7 = ["Q14_1", "Q14_2", "Q14_3", "Q14_4", "Q14_5", "Q14_6", "Q23"]
RULES = list("ABCDEF")
MIN_VOTERS = 30
MIN_PARTIES = 5
B_BOOT = 2000

PRIMARY = dict(name="primary", dims=X7, nu=9.0, weight="WGT3", mapping="official_SK_fix", fold_seed=SEED)


# ---------------------------------------------------------------- data
def load() -> tuple[pd.DataFrame, dict]:
    _, meta = pyreadstat.read_dta(DATA, metadataonly=True)
    # strL text columns fail to decode; none are needed
    strs = {c for c, t in meta.readstat_variable_types.items() if t == "string"}
    cols = [c for c in meta.column_names if c not in strs]
    df, meta = pyreadstat.read_dta(DATA, usecols=cols)
    df["elec"] = df.countrycode.astype(int).astype(str)
    be = df.countrycode == 1056
    df.loc[be & (df.meta_lang_be == 1), "elec"] = "1056FL"
    df.loc[be & (df.meta_lang_be == 2), "elec"] = "1056FR"
    labels = {
        "country": meta.value_labels[meta.variable_to_label["countrycode"]],
        "q9": meta.value_labels[meta.variable_to_label["Q9"]],
    }
    return df, labels


def valid(s: pd.Series) -> pd.Series:
    """0-10 scale items; 96/97/98/99 are not-asked / refusal / DK / NA."""
    return s.where(s <= 10)


def elec_name(e: str, labels) -> str:
    if e == "1056FL":
        return "Belgium (Flemish)"
    if e == "1056FR":
        return "Belgium (French)"
    return labels["country"][int(e)]


# ---------------------------------------------------------------- mapping
def derive_mapping(df: pd.DataFrame, labels) -> pd.DataFrame:
    P = df[Q10].apply(valid)
    L13 = df[Q13].apply(valid)
    Q11 = valid(df.Q11)
    rows = []
    for e, g in df.groupby("elec"):
        Pg = P.loc[g.index]
        slots = [i for i in range(10) if (g[Q10[i]] != 96).mean() > 0.5]
        v = g.Q9
        vc = v[v >= 100].value_counts()
        parties = [c for c, n in vc.items() if n >= 10]
        L = np.zeros((len(parties), len(slots)))
        R = np.zeros_like(L)
        for a, p in enumerate(parties):
            m = v == p
            R[a] = Pg.loc[m].iloc[:, slots].mean().values
            L[a] = R[a] - Pg.loc[~m].iloc[:, slots].mean().values
        ri, ci = linear_sum_assignment(-L)
        for a, b in zip(ri, ci):
            p, s = parties[a], slots[b]
            rows.append(dict(
                elec=e, q9=int(p), party=labels["q9"].get(p, str(p)), n_voters_all=int(vc[p]),
                slot=s + 1, q9_mod100_equals_slot=int(p) % 100 == s + 1,
                ptv_own_slot=R[a, b], ptv_next_slot=np.delete(R[a], b).max(),
                lift=L[a, b], lift_next=np.delete(L[a], b).max(),
                voters_top_slot=bool(R[a].argmax() == b), column_owner=bool(R[:, b].argmax() == a),
                voters_mean_Q11=Q11[g.index][v == p].mean(),
                slot_mean_q13=L13.loc[g.index, Q13[s]].mean() if s < 9 else np.nan,
            ))
    m = pd.DataFrame(rows)
    m["accepted"] = m.column_owner & (m.lift >= 2.0)
    m["accepted_strict"] = m.accepted & m.voters_top_slot
    return m


def load_official() -> pd.DataFrame:
    cp = pd.read_csv(PARTY_APPENDIX, encoding="latin-1", dtype=str)
    cp.columns = [c.strip() for c in cp.columns]
    cp = cp[cp.countrycode.notna()].copy()
    cp["countrycode"] = cp.countrycode.str.strip().replace({"1119": "1191"})  # Croatia typo in appendix
    cp["elec"] = cp.countrycode
    region = cp.Region.fillna("").str.strip()
    cp.loc[region.eq("Flanders"), "elec"] = "1056FL"
    cp.loc[region.eq("Wallonia"), "elec"] = "1056FR"
    cp["slot"] = pd.to_numeric(cp.Q10_PTV.str.extract(r"^\s*Q10_(\d+)\s*$")[0], errors="coerce")
    cp["composite"] = cp.Q10_PTV.fillna("").str.contains("mean")
    off = cp[cp.slot.notna()].copy()
    off["slot"] = off.slot.astype(int)
    assert (off.Unifed_party_code.str.strip().astype(int) == off.slot).all()
    for col in ("Q13_left_right", "Q24_EU"):
        assert (off[col].str.extract(r"(\d+)\s*$")[0].astype(int) == off.slot).all()
    return off[["elec", "slot", "Party_name_questionnaire", "English name", "Q9", "Q9n"]].rename(
        columns={"Party_name_questionnaire": "name", "English name": "name_en", "Q9": "cp_q9", "Q9n": "cp_q9n"})


def party_slot(df: pd.DataFrame, derived: pd.DataFrame, official: pd.DataFrame, how: str) -> pd.Series:
    """Slot (1-10) of each respondent's national-vote party under the chosen mapping; NaN if none."""
    voter = df.Q9 >= 100
    if how.startswith("official"):
        q9n = df.Q9n.where(voter)
        if how == "official_SK_fix":
            sk = df.countrycode == 1703
            q9n = q9n.mask(sk & (df.Q9 == 2505), 4).mask(sk & (df.Q9 == 2509), 5)
        ok = pd.Series(list(zip(df.elec, q9n)), index=df.index).isin(set(zip(official.elec, official.slot)))
        return q9n.where(ok)
    acc = derived[derived.accepted_strict if how == "derived_strict" else derived.accepted]
    key = dict(zip(zip(acc.elec, acc.q9), acc.slot))
    return pd.Series([key.get((e, q), np.nan) for e, q in zip(df.elec, df.Q9)], index=df.index, dtype=float)


def compare_mappings(df, derived, official) -> pd.DataFrame:
    """Derived slot vs official slot (via the data's Q9n) and vs the appendix's own Q9 column."""
    q9n = df[df.Q9 >= 100].groupby("Q9").Q9n.agg(lambda s: s.mode().iloc[0])
    offset = set(zip(official.elec, official.slot))
    c = derived.copy()
    c["data_q9n"] = c.q9.map(q9n)
    c["official_slot"] = [s if (e, s) in offset else np.nan for e, s in zip(c.elec, c.data_q9n)]
    cpq = official.assign(cp_q9=pd.to_numeric(official.cp_q9, errors="coerce")).dropna(subset=["cp_q9"])
    cpq = cpq.drop_duplicates(["elec", "cp_q9"], keep=False)
    j = dict(zip(zip(cpq.elec, cpq.cp_q9.astype(int)), cpq.slot))
    c["appendix_q9_slot"] = [j.get((e, q), np.nan) for e, q in zip(c.elec, c.q9)]
    names = dict(zip(zip(official.elec, official.slot), official.name.str.strip()))
    c["official_slot_name"] = [names.get((e, s), "") for e, s in zip(c.elec, c.official_slot)]
    c["derived_slot_name"] = [names.get((e, s), "") for e, s in zip(c.elec, c.slot)]
    c["match"] = c.slot == c.official_slot
    return c


# ---------------------------------------------------------------- fitting helpers
def wmean(X, w):
    return (w[:, None] * X).sum(0) / w.sum()


def wcov(X, w, mu):
    D = X - mu
    return (w[:, None] * D).T @ D / w.sum()


def kish(w):
    return w.sum() ** 2 / (w ** 2).sum()


def logmvn(X, mu, S):
    d = X.shape[1]
    Linv = np.linalg.inv(np.linalg.cholesky(S))
    z = (X - mu) @ Linv.T
    return -0.5 * (z ** 2).sum(1) - np.log(np.diag(np.linalg.cholesky(S))).sum() - 0.5 * d * np.log(2 * np.pi)


def mahal(X, mu, Sinv):
    D = X - mu
    return np.sqrt(np.einsum("ij,jk,ik->i", D, Sinv, D))


# ---------------------------------------------------------------- per-respondent metrics
def spearman(a, b):
    ra, rb = rankdata(a), rankdata(b)
    if ra.std() == 0 or rb.std() == 0:
        return np.nan
    return np.corrcoef(ra, rb)[0, 1]


def top_hit(score, ptv):
    """1 if the rule's top party is the highest-PTV party; ties in PTV get fractional credit."""
    top = np.argmax(score)
    best = np.flatnonzero(ptv == ptv.max())
    return (top in best) / len(best)


def run(df: pd.DataFrame, pslot: pd.Series, labels, cfg: dict):
    dims = cfg["dims"]
    rng = np.random.default_rng(cfg["fold_seed"])
    resp_rows, party_rows, stack_rows = [], [], []

    for e, g in df.groupby("elec"):
        Xraw = g[dims].apply(valid)
        ok = Xraw.notna().all(1)
        g = g[ok]
        if cfg["weight"]:
            w_all = g[cfg["weight"]].to_numpy(float)
        else:
            w_all = np.ones(len(g))
        Xr = Xraw[ok].to_numpy(float)
        mu0, sd0 = wmean(Xr, w_all), np.sqrt(np.diag(wcov(Xr, w_all, wmean(Xr, w_all))))
        X = (Xr - mu0) / sd0  # standardised within electorate, weighted

        vote = pslot.loc[g.index].to_numpy()
        counts = pd.Series(vote).value_counts()
        codes = np.sort(counts[counts >= MIN_VOTERS].index.to_numpy())
        if len(codes) < 2:
            continue
        slots = codes.astype(int) - 1
        K = len(codes)
        ptv = g[[Q10[s] for s in slots]].apply(valid).to_numpy(float)
        lr_place = np.column_stack([valid(g[Q13[s]]) if s < 9 else np.full(len(g), np.nan) for s in slots])
        eu_place = np.column_stack([valid(g[Q24[s]]) if s < 9 else np.full(len(g), np.nan) for s in slots])
        self_lr, self_eu = valid(g.Q11).to_numpy(float), valid(g.Q23).to_numpy(float)
        voted_k = np.array([np.flatnonzero(codes == v)[0] if v in codes else -1 for v in vote])

        fold = rng.permutation(np.arange(len(g)) % 2)
        scores = {r: np.full((len(g), K), np.nan) for r in RULES}
        logpi_mat = np.full((len(g), K), np.nan)
        dist_mat = np.full((len(g), K), np.nan)
        for f in (0, 1):
            tr, te = fold != f, fold == f
            mus, covs, ws, neff = [], [], [], []
            for k in range(K):
                m = tr & (vote == codes[k])
                Xk, wk = X[m], w_all[m]
                mus.append(wmean(Xk, wk))
                covs.append(wcov(Xk, wk, mus[-1]))
                ws.append(wk.sum())
                neff.append(kish(wk))
            ws, neff = np.array(ws), np.array(neff)
            pi = ws / ws.sum()
            S_pool = sum(ws[k] * covs[k] for k in range(K)) / ws.sum()
            S_pool_inv = np.linalg.inv(S_pool)
            Xt = X[te]
            for k in range(K):
                Sk = (neff[k] * covs[k] + cfg["nu"] * S_pool) / (neff[k] + cfg["nu"])
                ll = logmvn(Xt, mus[k], Sk)
                scores["A"][te, k] = np.log(pi[k]) + ll
                scores["B"][te, k] = ll
                scores["C"][te, k] = 0.5 * np.log(pi[k]) + ll
                dk = mahal(Xt, mus[k], S_pool_inv)
                scores["D"][te, k] = -dk
                scores["E"][te, k] = -np.sqrt(((Xt - mus[k]) ** 2).sum(1))
                lr_k = np.nansum(w_all[tr] * np.nan_to_num(lr_place[tr, k]) * ~np.isnan(lr_place[tr, k])) / \
                    np.sum(w_all[tr] * ~np.isnan(lr_place[tr, k]))
                eu_k = np.nansum(w_all[tr] * np.nan_to_num(eu_place[tr, k]) * ~np.isnan(eu_place[tr, k])) / \
                    np.sum(w_all[tr] * ~np.isnan(eu_place[tr, k]))
                scores["F"][te, k] = -np.sqrt((self_lr[te] - lr_k) ** 2 + (self_eu[te] - eu_k) ** 2)
                logpi_mat[te, k] = np.log(pi[k])
                dist_mat[te, k] = dk
                if f == 0:
                    party_rows.append(dict(elec=e, slot=slots[k] + 1,
                                           n_voters_complete=int((vote == codes[k]).sum())))

        for i in range(len(g)):
            rated = ~np.isnan(ptv[i])
            excl = rated.copy()
            if voted_k[i] >= 0:
                excl[voted_k[i]] = False
            row = dict(elec=e, w=w_all[i], voted_in_set=voted_k[i] >= 0,
                       n_rated=int(rated.sum()), n_rated_excl=int(excl.sum()))
            for r in RULES:
                s = scores[r][i]
                for tag, msk in (("excl", excl), ("incl", rated)):
                    mm = msk & ~np.isnan(s)
                    if mm.sum() >= 3:
                        row[f"rho_{tag}_{r}"] = spearman(s[mm], ptv[i, mm])
                        row[f"hit_{tag}_{r}"] = top_hit(s[mm], ptv[i, mm]) if not np.isnan(row[f"rho_{tag}_{r}"]) else np.nan
                    else:
                        row[f"rho_{tag}_{r}"] = row[f"hit_{tag}_{r}"] = np.nan
            resp_rows.append(row)
            for k in np.flatnonzero(excl):
                stack_rows.append((e, len(resp_rows) - 1, w_all[i], ptv[i, k], dist_mat[i, k], logpi_mat[i, k]))

    resp = pd.DataFrame(resp_rows)
    parties = pd.DataFrame(party_rows)
    stack = pd.DataFrame(stack_rows, columns=["elec", "rid", "w", "ptv", "dist", "logpi"])
    return resp, parties, stack


# ---------------------------------------------------------------- summaries
def bipolar_label(mean, lo, hi):
    crosses = lo <= 0 <= hi
    side = "positive" if mean > 0 else "negative"
    if not crosses:
        return f"Strong: clearly {side}" if abs(mean) >= 0.4 else f"Moderate: likely {side}"
    return f"Weak: possibly {side}" if abs(mean) >= 0.15 else "None: mixed signal"


def p_label(p, a, b):
    """Signal label for P(a beats b), stated on whichever side is favoured."""
    if p >= 0.5:
        lead, q = f"{a} > {b}", p
    else:
        lead, q = f"{b} > {a}", 1 - p
    if q >= 0.95:
        return f"Strong evidence {lead}"
    if q >= 0.90:
        return f"Moderate evidence {lead}"
    if q >= 0.80:
        return f"Directional {lead}"
    return "Inconclusive"


def size_label(p):
    """Directional-probability label for the sign of the log-share coefficient."""
    q, side = (p, "> 0") if p >= 0.5 else (1 - p, "< 0")
    tier = ("Strong evidence" if q >= 0.95 else "Moderate evidence" if q >= 0.90
            else "Directional" if q >= 0.80 else None)
    return f"{tier} size coefficient {side}" if tier else "Inconclusive"


def boot_unit(sub: pd.DataFrame, cols, rng, B=B_BOOT):
    """Weighted mean of each col plus B bootstrap means, resampling respondents."""
    w = sub.w.to_numpy()
    M = sub[cols].to_numpy(float)
    has = ~np.isnan(M)
    Mz = np.nan_to_num(M)
    point = (w[:, None] * Mz).sum(0) / (w[:, None] * has).sum(0)
    idx = rng.integers(0, len(sub), size=(B, len(sub)))
    cnt = np.zeros((B, len(sub)))
    np.add.at(cnt, (np.repeat(np.arange(B), len(sub)), idx.ravel()), 1)
    cw = cnt * w
    draws = (cw @ Mz) / (cw @ has)
    return point, draws


def summarise(resp, units, rng, prefix):
    out = {}
    cols = [f"{m}_{t}_{r}" for m in ("rho", "hit") for t in ("excl", "incl") for r in RULES]
    for u, members in units.items():
        sub = resp[resp.elec.isin(members)]
        point, draws = boot_unit(sub, cols, rng)
        out[u] = (point, draws, len(sub), {c: int(sub[c].notna().sum()) for c in cols})
    pooled_point = np.mean([v[0] for v in out.values()], axis=0)
    pooled_draws = np.mean([v[1] for v in out.values()], axis=0)
    out["Pooled (units equal)"] = (pooled_point, pooled_draws, sum(v[2] for v in out.values()),
                                   {c: sum(v[3][c] for k, v in out.items()) for c in cols})
    rows = []
    for u, (pt, dr, n, nn) in out.items():
        for j, c in enumerate(cols):
            m, t, r = c.split("_")
            lo, hi = np.percentile(dr[:, j], [2.5, 97.5])
            rows.append(dict(config=prefix, unit=u, metric=m, voted=t, rule=r, mean=pt[j], lo=lo, hi=hi,
                             n_resp=nn[c],
                             label=bipolar_label(pt[j], lo, hi) if m == "rho" else ""))
        for m in ("rho", "hit"):
            for t in ("excl", "incl"):
                ja = cols.index(f"{m}_{t}_A")
                for other in ("B", "C", "D", "E", "F"):
                    jo = cols.index(f"{m}_{t}_{other}")
                    diff = dr[:, ja] - dr[:, jo]
                    p = float((diff > 0).mean())
                    rows.append(dict(config=prefix, unit=u, metric=m, voted=t, rule=f"A-{other}",
                                     mean=pt[ja] - pt[jo], lo=np.percentile(diff, 2.5),
                                     hi=np.percentile(diff, 97.5), n_resp=nn[f"{m}_{t}_A"],
                                     p_A_beats=p, label=p_label(p, "A", other)))
    return pd.DataFrame(rows)


def fe_ols(sub: pd.DataFrame):
    """PTV ~ dist + logpi with respondent fixed effects (within transform), WLS, CR1 by respondent."""
    sub = sub.dropna()
    sub = sub[sub.groupby("rid").rid.transform("size") >= 2]
    Y = sub.ptv.to_numpy()
    Xm = sub[["dist", "logpi"]].to_numpy()
    gm = sub.groupby("rid")
    Yd = Y - gm.ptv.transform("mean").to_numpy()
    Xd = Xm - gm[["dist", "logpi"]].transform("mean").to_numpy()
    w = sub.w.to_numpy()
    XtWX = Xd.T @ (w[:, None] * Xd)
    beta = np.linalg.solve(XtWX, Xd.T @ (w * Yd))
    u = Yd - Xd @ beta
    sc = pd.DataFrame(w[:, None] * Xd * u[:, None]).groupby(sub.rid.to_numpy()).sum().to_numpy()
    G, N = len(sc), len(Y)
    meat = sc.T @ sc
    bread = np.linalg.inv(XtWX)
    V = bread @ meat @ bread * G / (G - 1)
    se = np.sqrt(np.diag(V))
    return beta, se, G, N


def size_test(stack, units, parties_per_unit, prefix):
    rows = []
    stacks = []
    for u, members in units.items():
        sub = stack[stack.elec.isin(members)].copy()
        sub["rid"] = sub.elec + ":" + sub.rid.astype(str)
        beta, se, G, N = fe_ols(sub)
        p = float(norm.cdf(beta[1] / se[1]))
        rows.append(dict(config=prefix, unit=u, n_parties=parties_per_unit[u], n_resp=G, n_obs=N,
                         b_dist=beta[0], se_dist=se[0], b_logpi=beta[1], se_logpi=se[1],
                         lo_logpi=beta[1] - 1.96 * se[1], hi_logpi=beta[1] + 1.96 * se[1],
                         p_logpi_pos=p, label=size_label(p)))
        sub = sub.copy()
        sub["w"] = sub.w / sub.drop_duplicates("rid").w.sum()  # units equally weighted when pooled
        stacks.append(sub)
    allst = pd.concat(stacks)
    beta, se, G, N = fe_ols(allst)
    p = float(norm.cdf(beta[1] / se[1]))
    rows.append(dict(config=prefix, unit="Pooled stacked (units equal)", n_parties=sum(parties_per_unit.values()),
                     n_resp=G, n_obs=N, b_dist=beta[0], se_dist=se[0], b_logpi=beta[1], se_logpi=se[1],
                     lo_logpi=beta[1] - 1.96 * se[1], hi_logpi=beta[1] + 1.96 * se[1],
                     p_logpi_pos=p, label=size_label(p)))
    cb = np.array([r["b_logpi"] for r in rows[:-1]])
    m, s = cb.mean(), cb.std(ddof=1) / np.sqrt(len(cb))
    p = float(norm.cdf(m / s))
    rows.append(dict(config=prefix, unit=f"Mean of {len(cb)} unit coefficients", n_parties=np.nan,
                     n_resp=np.nan, n_obs=np.nan, b_dist=np.mean([r["b_dist"] for r in rows[:-1]]),
                     se_dist=np.nan, b_logpi=m, se_logpi=s, lo_logpi=m - 1.96 * s, hi_logpi=m + 1.96 * s,
                     p_logpi_pos=p, label=size_label(p) + f"; {int((cb > 0).sum())} of {len(cb)} units > 0"))
    return pd.DataFrame(rows)


def units_from(parties: pd.DataFrame, labels):
    per = parties.groupby("elec").size()
    keep = [e for e, k in per.items() if k >= MIN_PARTIES]
    order = ["1528", "1276"] + sorted([e for e in keep if e not in ("1528", "1276")],
                                      key=lambda e: elec_name(e, labels))
    units = {elec_name(e, labels): [e] for e in order if e in keep}
    return units, {elec_name(e, labels): int(per[e]) for e in keep}


def main(configs):
    df, labels = load()
    derived = derive_mapping(df, labels)
    derived.to_csv(OUT / "party_slot_mapping.csv", index=False)
    official = load_official()
    # the appendix lists Greek slots 6-7 (To Potami, ANEL) whose PTV was never asked (all coded 96)
    official["asked_in_data"] = [(df.loc[df.elec == e, Q10[s - 1]] != 96).mean() > 0.5
                                 for e, s in zip(official.elec, official.slot)]
    official.to_csv(OUT / "official_slots.csv", index=False)
    official = official[official.asked_in_data]
    compare_mappings(df, derived, official).to_csv(OUT / "mapping_comparison.csv", index=False)
    # English names: the latin-1 appendix cannot hold Greek or Cyrillic party names
    names = dict(zip(zip(official.elec, official.slot), official.name_en.fillna("").str.strip()))
    all_sum, all_size, all_party = [], [], []
    for cfg in configs:
        rng = np.random.default_rng(SEED)
        pslot = party_slot(df, derived, official, cfg["mapping"])
        resp, parties, stack = run(df, pslot, labels, cfg)
        parties["official_name"] = [names.get((e, s), "") for e, s in zip(parties.elec, parties.slot)]
        units, kper = units_from(parties, labels)
        all_sum.append(summarise(resp, units, rng, cfg["name"]))
        all_size.append(size_test(stack, units, kper, cfg["name"]))
        parties["config"] = cfg["name"]
        all_party.append(parties)
        if cfg["name"] == "primary":
            resp.to_csv(OUT / "per_respondent_primary.csv", index=False)
            diag = dict(
                n_total=len(df),
                n_complete_x=int(df[X7].apply(valid).notna().all(1).sum()),
                n_in_units=int(resp.elec.isin(sum(units.values(), [])).sum()),
                kish_neff_by_unit={u: float(kish(resp[resp.elec.isin(m)].w.to_numpy())) for u, m in units.items()},
                parties_by_unit=kper,
            )
            (OUT / "diagnostics_primary.json").write_text(json.dumps(diag, indent=1))
        print(f"done {cfg['name']}", flush=True)
    pd.concat(all_sum).to_csv(OUT / "rule_scores.csv", index=False)
    pd.concat(all_size).to_csv(OUT / "size_test.csv", index=False)
    pd.concat(all_party).to_csv(OUT / "parties_used.csv", index=False)


CONFIGS = [
    PRIMARY,
    dict(PRIMARY, name="official_as_given", mapping="official"),
    dict(PRIMARY, name="derived", mapping="derived"),
    dict(PRIMARY, name="derived_strict", mapping="derived_strict"),
    dict(PRIMARY, name="plus_Q11", dims=X7 + ["Q11"]),
    dict(PRIMARY, name="nu30", nu=30.0),
    dict(PRIMARY, name="unweighted", weight=None),
] + [dict(PRIMARY, name=f"fold_seed_{s}", fold_seed=s) for s in (43, 44, 45, 46)]

if __name__ == "__main__":
    main(CONFIGS if "--primary-only" not in sys.argv else [PRIMARY])
