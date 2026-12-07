"""
hybrid_ballots.py
-----------------
The ballot rule every party-line ballot generator uses (docs/framework.md, "A ballot ranks the
voter's own party first, then the rest by distance"; viz/DECISIONS.md 2026-12-07).

  rank 1   the voter's argmax-posterior party (prob_cluster_k, the membership that also assigns
           respondents to parties).
  rank 2+  the other parties by distance from the voter's raw factor scores (FS_RT, FS_TR,
           FS_SO, FS_PC) to each party's mean; by default Mahalanobis under the pooled
           within-party covariance sum_k W_k S_k / sum_k W_k.

DISTANCE selects the metric for ranks 2+, in one place for every generator:
  "mahalanobis"  pooled within-party covariance (the ruled default).
  "euclidean"    Euclidean distance on FS_RT/TR/SO/PC, each standardized to unit
                 commonpostweight-weighted SD over the sample in use (the prototype's hybrid_euclid).
Callers pass commonpostweight so either metric runs; Mahalanobis does not use it.

Means, covariances and soft counts W_k come from one unweighted M-step on the responsibilities
in use, so the geometry follows whatever posteriors the caller hands in: the saved typology, a
bootstrap draw's refit on its own resample, or a dissolve scenario's renormalized posteriors
(the dissolved column holds no mass, so that party drops out of every ranking).

hybrid_scores() returns an (N, 10) matrix whose descending order is the ballot. Its values only
order parties: 0.5 on the first choice, the other 0.5 split by likelihood under the metric. They are not
vote shares and must never size a slate; slates size on the posterior (run_pure_multi_house_stv
n_candidates_for_district). The construction matches the prototype
analysis/theory_checks/equal_prior/run_hybrid_ballots.py bit for bit, so its rankings and tie
behaviour carry over. Within a party the slate order stays fixed (the runners' generate_ballots).

Inputs are row-aligned arrays; nothing here reads files or draws random numbers.
"""

import numpy as np
from scipy.special import logsumexp
from scipy.stats import multivariate_normal

FACTOR_COLS = ["FS_RT", "FS_TR", "FS_SO", "FS_PC"]  # raw clustering scores, sign-invariant here
N_SLOTS = 10
DISTANCE = "mahalanobis"
METRICS = ("mahalanobis", "euclidean")


def m_step(X: np.ndarray, R: np.ndarray) -> dict:
    """{slot: (soft count, mean, covariance)} from responsibilities R, every respondent weighted
    1. Same arithmetic as analysis/consolidation/consolidate.m_step with unit weights."""
    comp = {}
    for k in range(R.shape[1]):
        r = R[:, k] * np.ones(len(X))
        W = r.sum()
        if W <= 0:
            continue
        mu = r @ X / W
        d = X - mu
        comp[k] = (W, mu, (d * r[:, None]).T @ d / W)
    return comp


def party_geometry(X: np.ndarray, P: np.ndarray, w: np.ndarray | None = None,
                   metric: str | None = None) -> dict:
    """Party means plus what the metric needs: the pooled within-party covariance (Mahalanobis),
    or the weighted mean and SD of each factor over these rows (standardized Euclidean)."""
    metric = metric or DISTANCE
    assert metric in METRICS, metric
    X = np.asarray(X, dtype=np.float64)
    comp = m_step(X, np.asarray(P, dtype=np.float64))
    live = sorted(comp)
    g = {"metric": metric, "live": live, "means": {k: comp[k][1] for k in live}}
    if metric == "mahalanobis":
        W = np.array([comp[k][0] for k in live])
        g["pooled"] = sum(comp[k][0] * comp[k][2] for k in live) / W.sum()
    else:
        assert w is not None, "the standardized Euclidean metric needs commonpostweight"
        g["center"] = np.average(X, axis=0, weights=w)
        g["sd"] = np.sqrt(np.average((X - g["center"]) ** 2, axis=0, weights=w))
    return g


def _log_closeness(X: np.ndarray, g: dict) -> np.ndarray:
    """(N, live) log-likelihood under the metric's isotropic or pooled Gaussian; higher = nearer."""
    if g["metric"] == "mahalanobis":
        return np.column_stack([multivariate_normal(g["means"][k], g["pooled"]).logpdf(X) for k in g["live"]])
    Z = (X - g["center"]) / g["sd"]
    return np.column_stack([-0.5 * (((Z - (g["means"][k] - g["center"]) / g["sd"]) ** 2).sum(axis=1))
                            for k in g["live"]])


def hybrid_scores(P: np.ndarray, X: np.ndarray, w: np.ndarray | None = None,
                  geometry: dict | None = None) -> np.ndarray:
    """(N, 10) ranking scores: argmax-P party first, the rest by distance under DISTANCE.

    `w` is commonpostweight (row-aligned). `geometry` defaults to party_geometry(X, P, w); a
    bootstrap draw passes the geometry of its resample while scoring every row."""
    P = np.asarray(P, dtype=np.float64)
    X = np.asarray(X, dtype=np.float64)
    g = geometry if geometry is not None else party_geometry(X, P, w)
    live = g["live"]
    L = _log_closeness(X, g)
    top = np.searchsorted(live, P.argmax(axis=1))
    assert np.array_equal(np.asarray(live)[top], P.argmax(axis=1)), "a first choice has no party geometry"
    rows = np.arange(len(L))
    L[rows, top] = -np.inf
    rest = np.exp(L - logsumexp(L, axis=1, keepdims=True))
    H = 0.5 * (1 - 1e-9) * rest
    H[rows, top] = 0.5
    H /= H.sum(axis=1, keepdims=True)
    assert np.array_equal(H.argmax(axis=1), top)
    out = np.zeros((len(X), N_SLOTS))
    out[:, live] = H
    return out


def party_order(P: np.ndarray, X: np.ndarray, w: np.ndarray | None = None,
                geometry: dict | None = None) -> np.ndarray:
    """(N, 10) slot indices in ballot order (slots with no geometry last)."""
    return np.argsort(-hybrid_scores(P, X, w, geometry), axis=1, kind="stable")
