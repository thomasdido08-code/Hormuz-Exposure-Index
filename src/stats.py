"""Small statistics helpers: power, Holm, rank regression."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import norm, t as tdist


def min_detectable_rho(n: int, alpha: float = 0.05, power: float = 0.80) -> float:
    """Smallest |rho| detectable with given power, two-sided alpha, Fisher z approximation:
    atanh(rho) = (z_{1-alpha/2} + z_{power}) / sqrt(n - 3)."""
    if n is None or n <= 3:
        return np.nan
    return float(np.tanh((norm.ppf(1 - alpha / 2) + norm.ppf(power)) / np.sqrt(n - 3)))


def holm(p: pd.Series) -> pd.Series:
    """Holm step-down adjusted p-values; NaN entries are left out and stay NaN."""
    q = p.dropna()
    order = q.sort_values().index
    m, run, out = len(q), 0.0, {}
    for i, k in enumerate(order):
        run = max(run, min(1.0, (m - i) * q[k]))
        out[k] = run
    return pd.Series(out).reindex(p.index)


def rank_ols(y: pd.Series, X: pd.DataFrame, rank_cols: list[str]) -> pd.DataFrame:
    """OLS of rank(y) on rank(rank_cols) and the remaining (binary) columns, with intercept.
    Returns coefficient, SE, t and two-sided p per term. Descriptive only at small n."""
    d = pd.concat([y.rename("y"), X], axis=1).dropna()
    yy = d["y"].rank().to_numpy(float)
    cols = {"intercept": np.ones(len(d))}
    for c in X.columns:
        cols[c] = d[c].rank().to_numpy(float) if c in rank_cols else d[c].astype(float).to_numpy()
    A = np.column_stack(list(cols.values()))
    beta, *_ = np.linalg.lstsq(A, yy, rcond=None)
    resid = yy - A @ beta
    dof = len(d) - A.shape[1]
    s2 = resid @ resid / dof
    se = np.sqrt(np.diag(s2 * np.linalg.inv(A.T @ A)))
    tv = beta / se
    p = 2 * tdist.sf(np.abs(tv), dof)
    r2 = 1 - (resid @ resid) / ((yy - yy.mean()) @ (yy - yy.mean()))
    return pd.DataFrame({"term": list(cols), "coef": beta, "se": se, "t": tv, "p": p,
                         "n": len(d), "dof": dof, "r2": r2})
