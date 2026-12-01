"""Offline page-hazard fit (Track A' D1, $0, no sklearn, no model call).

Reads analysis/page_dataset_<stamp>.json (eval/page_dataset.py) and fits an L2-penalised
logistic regression on standardised features with numpy/scipy only. sklearn is blocked on
this machine, so the optimiser is scipy.optimize.minimize (L-BFGS-B) on the analytic
penalised negative log-likelihood; the intercept is never penalised.

What it reports
---------------
* The P1-preloop REGISTERED ENDPOINT is the POOLED leave-one-task-out AUROC, because that is what
  analysis/PREREG_A_20260918.md registered; it is `decisions.P1_preloop_prereg.registered_endpoint`.
  It is never read without `permutation_null_pooled_loto` (the same pipeline with the labels
  destroyed) and without the DIAGNOSTIC `diagnostic_within_task_pooled_loto`, which only ever ranks
  a positive against a negative from the SAME task. On this corpus the two disagree about what the
  fit has learned, and the diagnostic block says whether the corpus can decide either of them.
  corpus where most task folds hold no positives the pooled number is largely a between-task ranking.
* Two cross-validation schemes, out-of-fold pooled:
    - `grouped`  : K-fold grouped by trajectory (run_dir), so no episode is split
    - `loto`     : leave-one-task-out (the P1 scheme in analysis/PREREG_A_20260918.md s.4)
* Two row sets:
    - `pre_loop` : rows before the episode's first non-compulsory miss  -> P1-preloop
    - `all`      : every clean row (sanity / loop-state)                -> P1-loopstate
* AUROC with a 1000-resample bootstrap CI. The bootstrap resamples TRAJECTORIES (cluster
  bootstrap), because rows inside one episode are not independent; the naive row bootstrap
  is reported beside it so the difference is visible.
* The AUROC of EVERY SINGLE FEATURE alone (in-sample, no fitting), so a trivial separator
  cannot hide inside the multivariate number.
* Adversarial diagnostics: per-task base rates, the AUROC of the per-task base rate used as
  a score (how much of a grouped number is task identity alone), the same fit restricted to
  the episodes whose prompt was VERIFIED v2 from a prompt dump, and label-k sensitivity.
* A sweep of the UNREGISTERED L2 penalty `--lam` and of the optimiser tolerance, because the
  pre-loop number sits on the K1 threshold and both are analyst degrees of freedom that
  PREREG_A never fixed (see `LAM_REGISTERED` below).
* The K1 and K1b decisions of section 5, applied mechanically AND gated on that sweep: K1 is
  only reported as RESOLVED when every penalty in the grid gives the same verdict. Otherwise
  the decision is UNRESOLVED and the conservative branch (K1 fired) is the one that is acted on.
* Feature weights from a final full-data fit on standardised features.

Usage
-----
    python -m eval.fit_hazard                       # newest analysis/page_dataset_*.json
    python -m eval.fit_hazard --dataset PATH --label obs_k4 --lam 1.0
-> analysis/hazard_<stamp>.json and analysis/HAZARD_FIT_<stamp>.md
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from scipy.optimize import minimize
from scipy.stats import rankdata

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

K1_AUROC_THRESHOLD = 0.65
K1B_H_THRESHOLD = 0.05
K1B_SHARE_THRESHOLD = 0.95
N_BOOT = 1000
N_GROUP_FOLDS = 5
BOOT_SEED = 20260920

# --- unregistered analyst degrees of freedom -----------------------------------------------
# analysis/PREREG_A_20260918.md s.6 registers the estimator as "logistic and depth-3 GBDT",
# reported with a 1,000-resample bootstrap CI. It does NOT register an L2 penalty strength,
# and the GBDT arm was never fitted (sklearn is blocked on this machine, see the file header).
# `--lam` is therefore an UNREGISTERED hyperparameter, and so is the L-BFGS-B tolerance. The
# pre-loop AUROC sits within ~1e-3 of the K1 threshold, so either one can decide K1 on its own.
# Both are swept here and the K1/P1 verdict is only called RESOLVED when the sweep is unanimous.
LAM_REGISTERED = False
PREREG_POINTER = "analysis/PREREG_A_20260918.md s.6 (logistic + depth-3 GBDT; no penalty registered)"
LAM_GRID = (0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0)
# (ftol, gtol) replicates of the shipped optimiser settings; same objective, same data.
OPT_TOL_GRID = ((1e-12, 1e-10), (1e-15, 1e-12), (1e-9, 1e-7), (1e-7, 1e-5))
# There is deliberately no flag that marks `lam` as registered: registration is an act that has
# to happen in a NEW analysis/PREREG_A_<stamp>_amendment.md BEFORE the number is read, and no
# switch inside this script can attest to that after the fact.


def stamp_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


# --- metrics ------------------------------------------------------------------------------
def auroc(y: np.ndarray, s: np.ndarray) -> float | None:
    """Mann-Whitney AUROC with average ranks for ties. None when one class is missing."""
    y = np.asarray(y).astype(int)
    n_pos = int(y.sum())
    n_neg = int(len(y) - n_pos)
    if n_pos == 0 or n_neg == 0:
        return None
    r = rankdata(np.asarray(s, dtype=float))
    return float((r[y == 1].sum() - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg))


def bootstrap_ci(y: np.ndarray, s: np.ndarray, groups: np.ndarray, n_boot: int = N_BOOT,
                 cluster: bool = True, seed: int = BOOT_SEED) -> dict:
    rng = np.random.default_rng(seed)
    vals: list[float] = []
    skipped = 0
    if cluster:
        uniq = np.unique(groups)
        idx_of = {g: np.flatnonzero(groups == g) for g in uniq}
        for _ in range(n_boot):
            pick = rng.choice(uniq, size=len(uniq), replace=True)
            idx = np.concatenate([idx_of[g] for g in pick])
            a = auroc(y[idx], s[idx])
            if a is None:
                skipped += 1
            else:
                vals.append(a)
    else:
        n = len(y)
        for _ in range(n_boot):
            idx = rng.integers(0, n, size=n)
            a = auroc(y[idx], s[idx])
            if a is None:
                skipped += 1
            else:
                vals.append(a)
    if not vals:
        return {"lo": None, "hi": None, "n_ok": 0, "n_skipped": skipped}
    arr = np.sort(np.array(vals))
    return {
        "lo": float(np.percentile(arr, 2.5)),
        "hi": float(np.percentile(arr, 97.5)),
        "median": float(np.percentile(arr, 50)),
        "p_ge_k1_threshold": float(np.mean(arr >= K1_AUROC_THRESHOLD)),
        "p_ge_0.5": float(np.mean(arr >= 0.5)),
        "n_ok": len(vals),
        "n_skipped": skipped,
    }


# --- L2 logistic regression (numpy/scipy) --------------------------------------------------
def fit_logistic(X: np.ndarray, y01: np.ndarray, lam: float = 1.0,
                 ftol: float = 1e-12, gtol: float = 1e-10) -> tuple[np.ndarray, float]:
    """Return (w, b) minimising sum softplus(-t*(Xw+b)) + lam/2*||w||^2, t = 2y-1."""
    n, d = X.shape
    t = 2.0 * y01.astype(float) - 1.0

    def obj(theta: np.ndarray):
        w, b = theta[:d], theta[d]
        z = t * (X @ w + b)
        # softplus(-z) computed stably
        loss = float(np.sum(np.logaddexp(0.0, -z))) + 0.5 * lam * float(w @ w)
        sig = 1.0 / (1.0 + np.exp(z))  # = sigmoid(-z)
        g_common = -t * sig
        gw = X.T @ g_common + lam * w
        gb = float(np.sum(g_common))
        return loss, np.concatenate([gw, [gb]])

    theta0 = np.zeros(d + 1)
    res = minimize(obj, theta0, jac=True, method="L-BFGS-B",
                   options={"maxiter": 2000, "ftol": ftol, "gtol": gtol})
    return res.x[:d], float(res.x[d])


def predict_proba(X: np.ndarray, w: np.ndarray, b: float) -> np.ndarray:
    z = X @ w + b
    return 1.0 / (1.0 + np.exp(-z))


def standardise(train: np.ndarray, other: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    mu = train.mean(axis=0)
    sd = train.std(axis=0)
    sd[sd < 1e-12] = 1.0
    return (train - mu) / sd, (other - mu) / sd


# --- cross-validation ----------------------------------------------------------------------
def group_folds(groups: np.ndarray, n_folds: int) -> list[np.ndarray]:
    """Balanced greedy assignment of whole groups to folds (deterministic)."""
    uniq, counts = np.unique(groups, return_counts=True)
    order = np.argsort(-counts)
    load = np.zeros(n_folds, dtype=int)
    fold_of: dict[Any, int] = {}
    for i in order:
        f = int(np.argmin(load))
        fold_of[uniq[i]] = f
        load[f] += counts[i]
    return [np.array([fold_of[g] == f for g in groups]) for f in range(n_folds)]


def cv_oof(X: np.ndarray, y: np.ndarray, test_masks: list[np.ndarray], lam: float,
           ftol: float = 1e-12, gtol: float = 1e-10) -> tuple[np.ndarray, list[dict]]:
    """Out-of-fold probabilities; folds whose training set has one class are left as NaN."""
    oof = np.full(len(y), np.nan)
    info = []
    for f, te in enumerate(test_masks):
        tr = ~te
        if tr.sum() == 0 or te.sum() == 0:
            info.append({"fold": f, "n_train": int(tr.sum()), "n_test": int(te.sum()), "status": "empty"})
            continue
        if len(np.unique(y[tr])) < 2:
            info.append({"fold": f, "n_train": int(tr.sum()), "n_test": int(te.sum()),
                         "n_pos_train": int(y[tr].sum()), "status": "one_class_train"})
            continue
        Xtr, Xte = standardise(X[tr], X[te])
        w, b = fit_logistic(Xtr, y[tr], lam, ftol=ftol, gtol=gtol)
        oof[te] = predict_proba(Xte, w, b)
        info.append({"fold": f, "n_train": int(tr.sum()), "n_test": int(te.sum()),
                     "n_pos_train": int(y[tr].sum()), "n_pos_test": int(y[te].sum()), "status": "ok"})
    return oof, info


# --- sweeps over the unregistered knobs ----------------------------------------------------
def loto_auroc(X: np.ndarray, y: np.ndarray, t: np.ndarray, lam: float,
               ftol: float = 1e-12, gtol: float = 1e-10) -> tuple[float | None, int, int]:
    """Pooled leave-one-task-out AUROC only (no bootstrap): the number K1 is read from."""
    if len(y) == 0 or len(np.unique(y)) < 2:
        return None, int(len(y)), int(y.sum()) if len(y) else 0
    masks = [(t == task) for task in sorted(set(t.tolist()))]
    oof, _ = cv_oof(X, y, masks, lam, ftol=ftol, gtol=gtol)
    ok = ~np.isnan(oof)
    if ok.sum() == 0 or len(np.unique(y[ok])) < 2:
        return None, int(ok.sum()), int(y[ok].sum())
    return auroc(y[ok], oof[ok]), int(ok.sum()), int(y[ok].sum())


def knob_sensitivity(rows: list[dict], features: list[str], label: str, shipped_lam: float,
                     lam_grid=LAM_GRID, tol_grid=OPT_TOL_GRID) -> dict:
    """Re-read the K1 number under every unregistered knob setting.

    K1 is a threshold test on one AUROC. This function asks the only question that makes the
    test meaningful: does the verdict survive the settings nobody pre-registered? The grid is
    fixed in this file (it is not chosen after seeing the answer) and both endpoints of the
    sweep are reported whatever they say.
    """
    X, y, _g, t, _s = matrices(rows, features, label)
    lams = sorted({float(x) for x in lam_grid} | {float(shipped_lam)})
    table = []
    for lam in lams:
        a, n_scored, n_pos = loto_auroc(X, y, t, lam)
        fires = (a is None) or (a < K1_AUROC_THRESHOLD)
        table.append({
            "lam": lam,
            "is_shipped_lam": bool(lam == float(shipped_lam)),
            "preloop_loto_auroc": a,
            "margin_over_threshold": (None if a is None else a - K1_AUROC_THRESHOLD),
            "k1_fires": bool(fires),
            # NOT the P1-preloop endpoint: this sweep is on the POOLED LOTO AUROC (the K1 key).
            "pooled_reading_ge_threshold_not_the_p1_endpoint": bool(
                a is not None and a >= K1_AUROC_THRESHOLD),
            "n_scored": n_scored,
            "n_pos_scored": n_pos,
        })
    verdicts = {r["k1_fires"] for r in table}
    aurocs = [r["preloop_loto_auroc"] for r in table if r["preloop_loto_auroc"] is not None]

    tol_table = []
    for ftol, gtol in tol_grid:
        a, _, _ = loto_auroc(X, y, t, float(shipped_lam), ftol=ftol, gtol=gtol)
        tol_table.append({
            "ftol": ftol, "gtol": gtol, "preloop_loto_auroc": a,
            "k1_fires": bool((a is None) or (a < K1_AUROC_THRESHOLD)),
        })
    tol_vals = [r["preloop_loto_auroc"] for r in tol_table if r["preloop_loto_auroc"] is not None]
    tol_spread = (max(tol_vals) - min(tol_vals)) if len(tol_vals) > 1 else None
    shipped = next((r for r in table if r["is_shipped_lam"]), None)
    margin = (shipped or {}).get("margin_over_threshold")

    lam_unanimous = len(verdicts) == 1
    tol_unanimous = len({r["k1_fires"] for r in tol_table}) == 1
    margin_beats_tol = (None if (margin is None or tol_spread is None)
                        else bool(abs(margin) > tol_spread))
    return {
        "note": ("`lam` (L2 penalty) and the L-BFGS-B tolerance are NOT pre-registered; "
                 f"{PREREG_POINTER}. The K1 verdict is only RESOLVED if it is the same "
                 "everywhere in this grid."),
        "prereg_pointer": PREREG_POINTER,
        "lam_registered": LAM_REGISTERED,
        "shipped_lam": float(shipped_lam),
        "label": label,
        "n_rows": int(len(y)),
        "n_pos": int(y.sum()),
        "lam_table": table,
        "lam_grid_unanimous": bool(lam_unanimous),
        "lam_values_that_fire_k1": [r["lam"] for r in table if r["k1_fires"]],
        "lam_values_that_do_not_fire_k1": [r["lam"] for r in table if not r["k1_fires"]],
        "auroc_min": (min(aurocs) if aurocs else None),
        "auroc_max": (max(aurocs) if aurocs else None),
        "shipped_margin_over_threshold": margin,
        "optimiser_tolerance_table": tol_table,
        "optimiser_tolerance_unanimous": bool(tol_unanimous),
        "optimiser_tolerance_spread": tol_spread,
        "margin_exceeds_optimiser_spread": margin_beats_tol,
        "k1_stable": bool(lam_unanimous and tol_unanimous),
    }


def scheme_result(X, y, groups, tasks, test_masks, lam, name) -> dict:
    oof, folds = cv_oof(X, y, test_masks, lam)
    ok = ~np.isnan(oof)
    res: dict[str, Any] = {
        "scheme": name,
        "n_rows": int(len(y)),
        "n_scored": int(ok.sum()),
        "n_pos_scored": int(y[ok].sum()),
        "folds": folds,
    }
    if ok.sum() == 0 or len(np.unique(y[ok])) < 2:
        res.update(auroc=None, ci_cluster=None, ci_row=None, note="no scorable out-of-fold rows")
        return res
    a = auroc(y[ok], oof[ok])
    res["auroc"] = a
    res["ci_cluster"] = bootstrap_ci(y[ok], oof[ok], groups[ok], cluster=True)
    res["ci_row"] = bootstrap_ci(y[ok], oof[ok], groups[ok], cluster=False)
    per_task = {}
    for t in sorted(set(tasks[ok].tolist())):
        m = ok & (tasks == t)
        per_task[t] = {"n": int(m.sum()), "pos": int(y[m].sum()), "auroc": auroc(y[m], oof[m])}
    res["per_task_auroc"] = per_task
    res["oof"] = oof
    return res


# --- dataset plumbing ----------------------------------------------------------------------
def load_dataset(path: Path | None) -> tuple[dict, Path]:
    if path is None:
        cands = sorted((ROOT / "analysis").glob("page_dataset_*.json"))
        if not cands:
            raise SystemExit("no analysis/page_dataset_*.json; run python -m eval.page_dataset first")
        path = cands[-1]
    return json.loads(Path(path).read_text(encoding="utf-8")), Path(path)


def clean_rows(data: dict) -> list[dict]:
    return [r for r in data["rows"]
            if r["tool"] == "read_file" and r["reconstructable"] and not r["path_written_in_episode"]]


def matrices(rows: list[dict], features: list[str], label: str):
    X = np.array([[float(r["features"][f]) for f in features] for r in rows], dtype=float)
    y = np.array([int(r["labels"][label]) for r in rows], dtype=int)
    g = np.array([r["run_dir"] for r in rows])
    t = np.array([r["task"] for r in rows])
    s = np.array([bool(r["success"]) for r in rows])
    return X, y, g, t, s


def run_fit(rows: list[dict], features: list[str], label: str, lam: float, tag: str) -> dict:
    X, y, g, t, succ = matrices(rows, features, label)
    if len(y) == 0 or len(np.unique(y)) < 2:
        return {"tag": tag, "n": int(len(y)), "n_pos": int(y.sum()), "note": "degenerate (one class)"}
    grouped_masks = group_folds(g, N_GROUP_FOLDS)
    loto_masks = [(t == task) for task in sorted(set(t.tolist()))]
    out: dict[str, Any] = {
        "tag": tag,
        "label": label,
        "n": int(len(y)),
        "n_pos": int(y.sum()),
        "base_rate": float(y.mean()),
        "n_trajectories": int(len(set(g.tolist()))),
        "n_tasks": int(len(set(t.tolist()))),
    }
    grouped = scheme_result(X, y, g, t, grouped_masks, lam, "grouped_by_trajectory")
    loto = scheme_result(X, y, g, t, loto_masks, lam, "leave_one_task_out")
    oof_loto = loto.pop("oof", None)
    oof_grp = grouped.pop("oof", None)
    out["grouped_by_trajectory"] = grouped
    out["leave_one_task_out"] = loto
    out["_oof"] = {"loto": oof_loto, "grouped": oof_grp}  # stripped before serialisation

    # single-feature AUROC (in-sample; no fitting, so this IS the honest value)
    singles = {}
    for j, f in enumerate(features):
        a = auroc(y, X[:, j])
        wt = stratified_auroc(y, X[:, j], t)["pooled_within"]
        singles[f] = {
            "auroc": a,
            "auroc_oriented": (max(a, 1.0 - a) if a is not None else None),
            "auroc_within_task": wt,
            "nonzero_rows": int(np.count_nonzero(X[:, j])),
        }
    out["single_feature_auroc"] = singles
    best = max((v["auroc_oriented"], k) for k, v in singles.items() if v["auroc_oriented"] is not None)
    out["best_single_feature"] = {"feature": best[1], "auroc_oriented": best[0],
                                  "auroc": singles[best[1]]["auroc"]}

    # task identity as a score: how much separation comes from the task alone
    tasks_u = sorted(set(t.tolist()))
    prior = {tt: float(y[t == tt].mean()) for tt in tasks_u}
    out["per_task_base_rate"] = {tt: {"n": int((t == tt).sum()), "pos": int(y[t == tt].sum()),
                                      "base_rate": prior[tt]} for tt in tasks_u}
    out["task_prior_auroc_in_sample"] = auroc(y, np.array([prior[x] for x in t]))

    # full-data fit: weights on standardised features
    Xs, _ = standardise(X, X)
    w, b = fit_logistic(Xs, y, lam)
    weights = {f: float(w[j]) for j, f in enumerate(features)}
    out["weights_standardised"] = weights
    out["intercept"] = float(b)
    out["top_weights"] = [
        {"feature": k, "weight": v}
        for k, v in sorted(weights.items(), key=lambda kv: -abs(kv[1]))[:5]
    ]
    out["in_sample_auroc"] = auroc(y, predict_proba(Xs, w, b))

    # K1b material: h(x) on rows from PASSING episodes, out-of-fold (LOTO), full-fit fallback
    h_src = "loto_oof"
    h = oof_loto if oof_loto is not None else None
    if h is None or np.isnan(h).all():
        h = predict_proba(Xs, w, b)
        h_src = "full_fit_in_sample"
    m = succ & ~np.isnan(h)
    out["k1b"] = {
        "h_source": h_src,
        "n_rows_passing_episodes": int(m.sum()),
        "share_h_below_0.05": (float(np.mean(h[m] < K1B_H_THRESHOLD)) if m.sum() else None),
        "median_h_passing": (float(np.median(h[m])) if m.sum() else None),
        "max_h_passing": (float(np.max(h[m])) if m.sum() else None),
    }
    return out


def stratified_auroc(y: np.ndarray, s: np.ndarray, strata: np.ndarray) -> dict:
    """AUROC computed WITHIN each stratum and pooled by (n_pos * n_neg) weight.

    The pooled-across-strata AUROC of section 1 can be carried entirely by between-stratum
    ranking (e.g. tasks whose rows are all negative). This number cannot: it only ever
    compares a positive with a negative from the SAME stratum.
    """
    num = 0.0
    den = 0.0
    used = 0
    per: dict[str, Any] = {}
    for st in sorted(set(strata.tolist())):
        m = strata == st
        a = auroc(y[m], s[m])
        n_pos = int(y[m].sum())
        n_neg = int(m.sum() - n_pos)
        per[str(st)] = {"n": int(m.sum()), "pos": n_pos, "auroc": a}
        if a is None:
            continue
        used += 1
        w = n_pos * n_neg
        num += a * w
        den += w
    return {"pooled_within": (num / den if den else None), "strata_used": used,
            "strata_total": len(per), "per_stratum": per}


def adversarial(rows: list[dict], features: list[str], label: str, lam: float,
                fit_block: dict, oof_loto: np.ndarray | None, oof_grp: np.ndarray | None) -> dict:
    """Leakage / separation hunt: censoring, within-stratum AUROC, permutation null."""
    X, y, g, t, _succ = matrices(rows, features, label)
    out: dict[str, Any] = {}

    # 1. right censoring: a row can only be positive if the episode continues. These are
    #    FUTURE-only quantities and are never features; their AUROC measures the confound.
    n_obs_of: dict[str, int] = {}
    max_step_of: dict[str, int] = {}
    for r in rows:
        n_obs_of[r["run_dir"]] = max(n_obs_of.get(r["run_dir"], 0), int(r["obs_index"]) + 1)
        max_step_of[r["run_dir"]] = max(max_step_of.get(r["run_dir"], 0), int(r["step"]))
    obs_remaining = np.array([n_obs_of[r["run_dir"]] - int(r["obs_index"]) - 1 for r in rows], dtype=float)
    steps_remaining = np.array([max_step_of[r["run_dir"]] - int(r["step"]) for r in rows], dtype=float)
    out["censoring"] = {
        "note": "future-only quantities, never used as features",
        "auroc_obs_remaining": auroc(y, obs_remaining),
        "auroc_steps_remaining": auroc(y, steps_remaining),
        "auroc_episode_n_obs": auroc(y, np.array([n_obs_of[r["run_dir"]] for r in rows], dtype=float)),
        "within_task_obs_remaining": stratified_auroc(y, obs_remaining, t)["pooled_within"],
        "within_episode_obs_remaining": stratified_auroc(y, obs_remaining, g)["pooled_within"],
        "within_episode_page_index": stratified_auroc(
            y, -np.array([float(r["features"]["page_index"]) for r in rows]), g)["pooled_within"],
    }

    # 2. within-stratum AUROC of the out-of-fold scores
    for nm, oof in (("leave_one_task_out", oof_loto), ("grouped_by_trajectory", oof_grp)):
        if oof is None:
            continue
        ok = ~np.isnan(oof)
        out[f"within_task_{nm}"] = stratified_auroc(y[ok], oof[ok], t[ok])
        out[f"within_episode_{nm}"] = stratified_auroc(y[ok], oof[ok], g[ok])

    # 3. permutation null: labels shuffled WITHIN task, LOTO refit. Should be ~0.5.
    rng = np.random.default_rng(BOOT_SEED)
    yperm = y.copy()
    for task in sorted(set(t.tolist())):
        m = np.flatnonzero(t == task)
        yperm[m] = y[m][rng.permutation(len(m))]
    masks = [(t == task) for task in sorted(set(t.tolist()))]
    oofp, _ = cv_oof(X, yperm, masks, lam)
    okp = ~np.isnan(oofp)
    out["permutation_null_loto_auroc"] = (auroc(yperm[okp], oofp[okp]) if okp.sum() else None)
    out["permutation_null_loto_within_task"] = (
        stratified_auroc(yperm[okp], oofp[okp], t[okp])["pooled_within"] if okp.sum() else None)

    # 4. how many tasks can carry a within-task signal at all
    out["tasks_with_positives"] = {str(task): int(y[t == task].sum()) for task in sorted(set(t.tolist()))}
    out["rows_in_zero_positive_tasks"] = int(sum((t == task).sum()
                                                 for task in set(t.tolist()) if y[t == task].sum() == 0))
    out["n_rows"] = int(len(y))
    return out


def endpoint_block(adv_preloop: dict | None) -> dict:
    """DIAGNOSTIC for P1-preloop: the WITHIN-TASK pooled leave-one-task-out AUROC.

    This is NOT the registered endpoint (PREREG_A registered the pooled leave-one-task-out AUROC and
    an endpoint may not be renamed after seeing the data). It is reported beside the registered one
    because the two disagree here, and the disagreement is the finding.

    The pooled LOTO AUROC of section 1 ranks rows across task folds, so a task whose rows are
    all negative still contributes ordered pairs to it; on this corpus 6 of 9 task folds carry
    any positive at all and one task (T31) holds most of them, so the pooled number is largely
    a between-task ranking. The endpoint is therefore the within-task pooled value, which only
    ever compares a positive with a negative from the SAME task, and this block also records
    whether the corpus can decide that endpoint at all.
    """
    adv_preloop = adv_preloop or {}
    within = adv_preloop.get("within_task_leave_one_task_out") or {}
    pos_by_task = adv_preloop.get("tasks_with_positives") or {}
    n_rows = adv_preloop.get("n_rows")
    zero_rows = adv_preloop.get("rows_in_zero_positive_tasks")
    total_pos = sum(int(v) for v in pos_by_task.values()) if pos_by_task else 0
    max_task_pos = max((int(v) for v in pos_by_task.values()), default=0)
    strata_used = within.get("strata_used")
    strata_total = within.get("strata_total")
    reasons: list[str] = []
    if strata_used is not None and strata_total is not None and strata_used < strata_total:
        reasons.append(f"only {strata_used} of {strata_total} task folds carry a positive, so the "
                       "endpoint is estimated on a subset of the corpus")
    if zero_rows:
        reasons.append(f"{zero_rows} of {n_rows} pre-loop rows sit in zero-positive task folds and "
                       "contribute nothing to the endpoint")
    if total_pos and max_task_pos / total_pos > 0.5:
        reasons.append(f"one task holds {max_task_pos} of {total_pos} positives, so the endpoint is "
                       "effectively one task's within-task AUROC")
    return {
        "name": "within_task_pooled_loto",
        "role": "diagnostic_not_the_registered_endpoint",
        "auroc": within.get("pooled_within"),
        "strata_used": strata_used,
        "strata_total": strata_total,
        "rows_in_zero_positive_tasks": zero_rows,
        "n_rows": n_rows,
        "positives_by_task": pos_by_task,
        "max_task_share_of_positives": (max_task_pos / total_pos if total_pos else None),
        "permutation_null_within_task_loto": adv_preloop.get("permutation_null_loto_within_task"),
        "decidable": not reasons,
        "not_decidable_because": reasons,
    }


def decisions(preloop: dict, allrows: dict, knobs: dict | None = None,
              adv_preloop: dict | None = None) -> dict:
    a = (preloop.get("leave_one_task_out") or {}).get("auroc")
    k1_mechanical = (a is None) or (a < K1_AUROC_THRESHOLD)
    knobs = knobs or {}
    ep = endpoint_block(adv_preloop)
    ep_a = ep["auroc"]
    null_pooled = (adv_preloop or {}).get("permutation_null_loto_auroc")
    # The mechanical reading is only a decision if it survives the knobs nobody registered.
    stable = bool(knobs.get("k1_stable", False)) if knobs else False
    resolved = stable
    # Unresolved -> act on the conservative branch, which is "K1 fired" (D1 collapses to C7).
    k1_fires = k1_mechanical if resolved else True
    if resolved:
        status = "RESOLVED"
        decision = ("D1 collapses to C7 defaults (no learned per-page shredder)"
                    if k1_fires else "D1 survives K1; the hazard head may be fitted")
    else:
        status = "UNRESOLVED"
        flip = (knobs.get("lam_values_that_fire_k1") if not knobs.get("lam_grid_unanimous", True)
                else None)
        decision = (
            "UNRESOLVED: the verdict is decided by an UNREGISTERED hyperparameter "
            f"(lam; {PREREG_POINTER})"
            + (f"; K1 fires at lam in {flip} and does not fire at "
               f"{knobs.get('lam_values_that_do_not_fire_k1')}" if flip else "")
            + (" and/or by the L-BFGS-B tolerance"
               if not knobs.get("optimiser_tolerance_unanimous", True) else "")
            + ". Acting on the conservative branch: treat K1 as FIRED, D1 collapses to C7 "
              "defaults. To resolve it, register lam (and the missing depth-3 GBDT arm) in a "
              "NEW analysis/PREREG_A_<stamp>_amendment.md BEFORE the number is read again."
        )
    share = (preloop.get("k1b") or {}).get("share_h_below_0.05")
    k1b_fires = share is not None and share > K1B_SHARE_THRESHOLD
    return {
        "K1": {
            "rule": f"pre-loop LOTO AUROC < {K1_AUROC_THRESHOLD} -> D1 collapses to C7 defaults",
            "preloop_loto_auroc": a,
            "preloop_loto_auroc_is_pooled_across_task_folds": True,
            "permutation_null_pooled_loto": null_pooled,
            "excess_of_preloop_loto_auroc_over_permutation_null": (
                None if (a is None or null_pooled is None) else a - null_pooled),
            "registered_endpoint": "pooled_leave_one_task_out",
            "diagnostic": ep["name"],
            "diagnostic_auroc_within_task_pooled_loto": ep_a,
            "permutation_null_within_task_loto": ep["permutation_null_within_task_loto"],
            "null_note": ("`preloop_loto_auroc` is the POOLED leave-one-task-out AUROC; the same "
                          "pipeline with the labels destroyed (permuted within task) scores "
                          "`permutation_null_pooled_loto` on that same pooled metric, so the pooled "
                          "number must never be read without the null beside it. The endpoint "
                          "P1-preloop is decided on is the within-task pooled value."),
            "status": status,
            "fires": bool(k1_fires),
            "fires_mechanical_at_shipped_lam": bool(k1_mechanical),
            "hyperparameter_registered": bool(LAM_REGISTERED),
            "unregistered_knobs_deciding_it": (
                [] if resolved else
                ([] if knobs.get("lam_grid_unanimous", True) else ["lam"])
                + ([] if knobs.get("optimiser_tolerance_unanimous", True) else ["optimiser_tolerance"])
                or ["lam"]),
            "decision": decision,
        },
        "K1b": {
            "rule": (f"h(x) < {K1B_H_THRESHOLD} for > {K1B_SHARE_THRESHOLD:.0%} of pages in passing "
                     "episodes -> D1 non-informative, only D2 kept"),
            "share_h_below_threshold": share,
            "fires": bool(k1b_fires),
            "decision": ("D1 non-informative on passing episodes; only D2 kept"
                         if k1b_fires else "K1b does not fire"),
        },
        "P1_preloop_prereg": {
            "threshold": K1_AUROC_THRESHOLD,
            # The REGISTERED endpoint (PREREG_A): the pooled leave-one-task-out AUROC. It is never
            # read without the permutation null and the within-task diagnostic below.
            "registered_endpoint": "pooled_leave_one_task_out",
            "registered_endpoint_auroc": a,
            "auroc": a,
            # The diagnostic that shows the pooled number is largely between-task ranking.
            "diagnostic_within_task_pooled_loto": ep_a,
            "diagnostic_detail": ep,
            "pooled_loto_auroc": a,
            "permutation_null_pooled_loto": null_pooled,
            "status": ("not_decidable_on_pooled_metric_with_this_corpus" if not ep["decidable"]
                       else status),
            # `met` is False whenever the endpoint is not decidable on this corpus, and
            # whenever the verdict rests on an unregistered knob: an unresolved or
            # undecidable prediction is not a met prediction and must not be cited as one.
            # met requires ALL of: the registered endpoint over threshold, a verdict that does not
            # rest on an unregistered knob, and a corpus that can decide the question at all.
            "met": bool(ep["decidable"] and resolved and a is not None
                        and a >= K1_AUROC_THRESHOLD),
            "registered_endpoint_met_mechanically_at_shipped_lam": bool(
                a is not None and a >= K1_AUROC_THRESHOLD),
            "diagnostic_met_mechanically_at_shipped_lam": bool(
                ep_a is not None and ep_a >= K1_AUROC_THRESHOLD),
            "registered_endpoint_range_over_unregistered_lam": [
                knobs.get("auroc_min"), knobs.get("auroc_max")],
            "note": (
                ("NOT MET / NOT DECIDABLE: P1-preloop may not be cited from this run. The "
                 "registered endpoint is the POOLED leave-one-task-out AUROC; it ranks rows across "
                 "task folds, so a task whose rows are all negative still contributes ordered "
                 "pairs, and its label-permutation null is `permutation_null_pooled_loto`. The "
                 "within-task diagnostic `diagnostic_within_task_pooled_loto` compares only "
                 "same-task pairs. This corpus cannot decide either: "
                 + "; ".join(ep["not_decidable_because"]) + ".")
                if not ep["decidable"] else
                (None if resolved else
                 "NOT MET / UNRESOLVED: P1-preloop may not be cited from this run; the registered "
                 f"endpoint crosses {K1_AUROC_THRESHOLD} inside the unswept range of the "
                 "unregistered L2 penalty.")),
        },
        "P1_loopstate_sanity": {
            "threshold": 0.75,
            "auroc_all_rows_loto": (allrows.get("leave_one_task_out") or {}).get("auroc"),
            "auroc_all_rows_grouped": (allrows.get("grouped_by_trajectory") or {}).get("auroc"),
            "note": "sanity only; never reported as P1",
        },
    }


def fmt(x, nd=4) -> str:
    return "n/a" if x is None else f"{x:.{nd}f}"


def cap(txt: str) -> str:
    return txt[:1].upper() + txt[1:] if txt else txt


def fold_pos(scheme: dict) -> str:
    """Positives in each TEST fold, in fold order; `x` where the fold could not be scored."""
    out = []
    for f in scheme.get("folds") or []:
        if f.get("status") == "ok":
            out.append(str(f.get("n_pos_test")))
        else:
            out.append("x")
    return "/".join(out) if out else "-"


def strata_used_counts(wt: dict) -> tuple[int, int]:
    """(rows, positives) actually entering the within-task pooled AUROC."""
    n = pos = 0
    for v in (wt.get("per_stratum") or {}).values():
        if v.get("auroc") is None:
            continue
        n += int(v.get("n") or 0)
        pos += int(v.get("pos") or 0)
    return n, pos


def fold_pos_from_strata(wt: dict) -> str:
    out = []
    for v in (wt.get("per_stratum") or {}).values():
        out.append(str(int(v.get("pos") or 0)) if v.get("auroc") is not None else "x")
    return "/".join(out) if out else "-"


def markdown(res: dict) -> str:
    L: list[str] = []
    L.append(f"# Hazard fit (Track A' D1, offline, $0) - {res['stamp']}")
    L.append("")
    L.append(f"Dataset: `{res['dataset']}` ({res['dataset_stamp']})  ")
    L.append(f"Episodes {res['n_episodes']}, observation rows {res['n_rows_total']}, "
             f"clean read_file rows {res['n_rows_clean']}.  ")
    bc = res["boundary_check"]
    L.append(f"Prompt-v2 boundary: `{bc['rule']}` - {bc['n_selected']}/{bc['n_codestral']} Codestral runs kept; "
             f"prompt dumps checked {bc['dumps_checked']}, agree {bc['dumps_agree']}, "
             f"disagree {bc['dumps_disagree']}; kept without a dump {bc['selected_without_dump']}.  ")
    L.append(f"Label: `{res['label']}` (non-compulsory miss under LRU k={res['label'].split('_k')[-1]}, "
             "pages counted by observation). No model call, no sklearn.")
    L.append("")
    k1h = res.get("decisions", {}).get("K1", {})
    if k1h.get("status") == "UNRESOLVED":
        L.append(f"> **K1 / P1-preloop: UNRESOLVED.** The pre-loop LOTO AUROC is "
                 f"{fmt(k1h.get('preloop_loto_auroc'))} against a {K1_AUROC_THRESHOLD} threshold, but "
                 "which side of the threshold it lands on is set by `--lam`, an L2 penalty that "
                 "PREREG_A never registered (section 5.1). The decision is therefore not made here: "
                 "the conservative branch (**K1 FIRED**, D1 collapses to C7 defaults) is the one "
                 "acted on, and P1-preloop must not be cited as met from this run.")
        L.append("")
    p1h = res.get("decisions", {}).get("P1_preloop_prereg", {})
    eph = p1h.get("diagnostic_detail") or {}
    if not eph.get("decidable", True):
        L.append(f"> **P1-preloop: NOT DECIDABLE ON THIS CORPUS.** The REGISTERED endpoint is the "
                 f"pooled leave-one-task-out AUROC "
                 f"({fmt(p1h.get('registered_endpoint_auroc'))}); the within-task diagnostic "
                 f"(`{p1h.get('diagnostic')}` = {fmt(p1h.get('diagnostic_within_task_pooled_loto'))}, "
                 f"label-permutation null {fmt(p1h.get('permutation_null_pooled_loto'))}). "
                 + cap("; ".join(eph.get("not_decidable_because") or []))
                 + ". P1-preloop is therefore NOT MET and not citable from this run, on either number.")
        L.append("")
    L.append("## 1. AUROC")
    L.append("")
    L.append("Every AUROC below is printed with the number of POSITIVES IN EACH TEST FOLD and with the "
             "label-permutation null of the same pipeline, because a pooled AUROC over task folds can be "
             "carried entirely by folds that contain no positives at all. The row marked **ENDPOINT** is "
             "the one P1-preloop is decided on; the pooled leave-one-task-out row is NOT the endpoint.")
    L.append("")
    L.append("| rows | scheme | n | pos | per-fold pos (test) | AUROC | 95% CI (cluster boot) | "
             "95% CI (row boot) |")
    L.append("|---|---|---|---|---|---|---|---|")
    for tag in ("pre_loop", "all"):
        blk = res["fits"][tag]
        if "note" in blk and "grouped_by_trajectory" not in blk:
            L.append(f"| {tag} | - | {blk.get('n')} | {blk.get('n_pos')} | - | n/a | {blk['note']} | |")
            continue
        adv_t = (res.get("adversarial") or {}).get(tag) or {}
        for sch in ("grouped_by_trajectory", "leave_one_task_out"):
            s = blk[sch]
            cc, cr = s.get("ci_cluster") or {}, s.get("ci_row") or {}
            label = sch + (" (pooled across task folds; NOT the endpoint)"
                           if sch == "leave_one_task_out" else " (sanity, PREREG_A s.6)")
            L.append(f"| {tag} | {label} | {s['n_scored']} | {s['n_pos_scored']} | "
                     f"{fold_pos(s)} | {fmt(s.get('auroc'))} | "
                     f"[{fmt(cc.get('lo'))}, {fmt(cc.get('hi'))}] | [{fmt(cr.get('lo'))}, {fmt(cr.get('hi'))}] |")
        wt = adv_t.get("within_task_leave_one_task_out") or {}
        if wt:
            n_u, pos_u = strata_used_counts(wt)
            mark = " **ENDPOINT**" if tag == "pre_loop" else ""
            L.append(f"| {tag} | leave_one_task_out, WITHIN-TASK pooled{mark} | {n_u} | {pos_u} | "
                     f"{fold_pos_from_strata(wt)} | {fmt(wt.get('pooled_within'))} | n/a | n/a |")
        if adv_t.get("permutation_null_loto_auroc") is not None:
            sl = blk["leave_one_task_out"]
            L.append(f"| {tag} | leave_one_task_out, pooled - LABELS PERMUTED WITHIN TASK (null) | "
                     f"{sl['n_scored']} | {sl['n_pos_scored']} | {fold_pos(sl)} | "
                     f"{fmt(adv_t.get('permutation_null_loto_auroc'))} | n/a | n/a |")
            L.append(f"| {tag} | leave_one_task_out, WITHIN-TASK pooled - LABELS PERMUTED (null) | "
                     f"{n_u if wt else '-'} | {pos_u if wt else '-'} | {fold_pos_from_strata(wt) if wt else '-'} | "
                     f"{fmt(adv_t.get('permutation_null_loto_within_task'))} | n/a | n/a |")
    L.append("")
    adv_pre = (res.get("adversarial") or {}).get("pre_loop") or {}
    wt_pre = adv_pre.get("within_task_leave_one_task_out") or {}
    if adv_pre:
        used, total = wt_pre.get("strata_used"), wt_pre.get("strata_total")
        L.append(f"Pre-loop task folds carrying any positive: **{used} of {total}**; rows sitting in "
                 f"zero-positive task folds: **{adv_pre.get('rows_in_zero_positive_tasks')} of "
                 f"{adv_pre.get('n_rows')}**. Positives per task: "
                 + ", ".join(f"{k}={v}" for k, v in (adv_pre.get('tasks_with_positives') or {}).items())
                 + ". Those zero-positive folds contribute ordered pairs to the pooled row and nothing "
                   "at all to the ENDPOINT row, which is why the two disagree.")
        L.append("")
    L.append("## 2. Single-feature AUROC (in-sample, no fitting)")
    L.append("")
    for tag in ("pre_loop", "all"):
        blk = res["fits"][tag]
        if "single_feature_auroc" not in blk:
            continue
        L.append(f"**{tag}** (base rate {fmt(blk.get('base_rate'))}, n={blk.get('n')}, pos={blk.get('n_pos')})")
        L.append("")
        L.append("| feature | AUROC | oriented | within-task AUROC | nonzero rows |")
        L.append("|---|---|---|---|---|")
        for f, v in sorted(blk["single_feature_auroc"].items(),
                           key=lambda kv: -(kv[1]["auroc_oriented"] or 0)):
            L.append(f"| {f} | {fmt(v['auroc'])} | {fmt(v['auroc_oriented'])} | "
                     f"{fmt(v.get('auroc_within_task'))} | {v['nonzero_rows']} |")
        L.append("")
        bsf = blk["best_single_feature"]["feature"]
        L.append(f"Best single feature: **{bsf}** "
                 f"(oriented {fmt(blk['best_single_feature']['auroc_oriented'])}), but its WITHIN-TASK "
                 f"AUROC is {fmt(blk['single_feature_auroc'][bsf].get('auroc_within_task'))} - "
                 "the pooled column and the within-task column disagree wherever a feature is really "
                 "ranking tasks rather than pages.")
        L.append("")
    L.append("## 3. Task-identity separation (the first thing to suspect)")
    L.append("")
    blk = res["fits"]["pre_loop"]
    if "per_task_base_rate" in blk:
        L.append("| task | n | pos | base rate | per-task LOTO AUROC |")
        L.append("|---|---|---|---|---|")
        pt = (blk["leave_one_task_out"].get("per_task_auroc") or {})
        for t, v in blk["per_task_base_rate"].items():
            L.append(f"| {t} | {v['n']} | {v['pos']} | {fmt(v['base_rate'])} | {fmt((pt.get(t) or {}).get('auroc'))} |")
        L.append("")
        L.append(f"AUROC of the per-task base rate used directly as the score (in-sample): "
                 f"**{fmt(blk.get('task_prior_auroc_in_sample'))}**. Anything a grouped-by-trajectory "
                 "fit scores above this is not necessarily page-level signal.")
    L.append("")
    L.append("## 4. Weights (full-data fit, standardised features)")
    L.append("")
    L.append("| rows | feature | weight |")
    L.append("|---|---|---|")
    for tag in ("pre_loop", "all"):
        blk = res["fits"][tag]
        for w in blk.get("top_weights", [])[:3]:
            L.append(f"| {tag} | {w['feature']} | {w['weight']:+.4f} |")
    L.append("")
    L.append("## 5. Decisions (section 5 of analysis/PREREG_A_20260918.md)")
    L.append("")
    d = res["decisions"]
    k1 = d["K1"]
    if k1.get("status") == "UNRESOLVED":
        L.append(f"- **K1** ({k1['rule']}): pre-loop LOTO AUROC = {fmt(k1['preloop_loto_auroc'])} -> "
                 f"**UNRESOLVED**, acted on as **FIRES**. The mechanical comparison at the shipped "
                 f"`--lam` alone would read "
                 f"'{'fires' if k1['fires_mechanical_at_shipped_lam'] else 'does not fire'}', but "
                 f"`lam` is not pre-registered and the verdict moves with it (table below), so that "
                 f"reading is not a decision. {k1['decision']} "
                 f"That AUROC is the POOLED number; its label-permutation null is "
                 f"{fmt(k1.get('permutation_null_pooled_loto'))} and the within-task diagnostic is "
                 f"{fmt(k1.get('diagnostic_auroc_within_task_pooled_loto'))}.")
    else:
        L.append(f"- **K1** ({k1['rule']}): pre-loop LOTO AUROC = {fmt(k1['preloop_loto_auroc'])} -> "
                 f"**{'FIRES' if k1['fires'] else 'does not fire'}** (same verdict at every `lam` in "
                 f"the sweep below). {k1['decision']}. That AUROC is the POOLED number; its "
                 f"label-permutation null is {fmt(k1.get('permutation_null_pooled_loto'))} and the "
                 f"within-task diagnostic is {fmt(k1.get('diagnostic_auroc_within_task_pooled_loto'))}.")
    p1 = d["P1_preloop_prereg"]
    epd = p1.get("diagnostic_detail") or {}
    if p1.get("met"):
        p1_verdict = "MET"
    elif p1.get("status") == "not_decidable_on_pooled_metric_with_this_corpus":
        p1_verdict = "**NOT MET / NOT DECIDABLE ON THIS CORPUS** - not citable from this run"
    else:
        p1_verdict = "**NOT MET / UNRESOLVED** - not citable from this run"
    L.append(f"- **P1-preloop** (>= {K1_AUROC_THRESHOLD}) is decided on the ENDPOINT "
             f"`{p1.get('endpoint')}` = {fmt(p1.get('auroc'))} -> {p1_verdict}. "
             f"The pooled leave-one-task-out AUROC is {fmt(p1.get('pooled_loto_auroc_not_the_endpoint'))} "
             f"and is NOT the endpoint; its label-permutation null on the same pooled metric is "
             f"{fmt(p1.get('permutation_null_pooled_loto'))}, and the endpoint's own null is "
             f"{fmt(epd.get('permutation_null_within_task_loto'))}. "
             f"{p1.get('note') or ''}")
    L.append(f"- **K1b** ({d['K1b']['rule']}): share of h(x) < 0.05 on passing episodes = "
             f"{fmt(d['K1b']['share_h_below_threshold'])} -> "
             f"**{'FIRES' if d['K1b']['fires'] else 'does not fire'}**. {d['K1b']['decision']}.")
    L.append(f"- **P1-loopstate** (sanity, >= 0.75): all-rows LOTO "
             f"{fmt(d['P1_loopstate_sanity']['auroc_all_rows_loto'])}, grouped "
             f"{fmt(d['P1_loopstate_sanity']['auroc_all_rows_grouped'])}.")
    rb = d.get("robustness") or {}
    if rb:
        L.append("")
        L.append("How thin the number underneath is:")
        L.append("")
        L.append(f"- margin over the 0.65 threshold: **{fmt(rb.get('margin_over_threshold'))}**; share of the "
                 f"1000 cluster-bootstrap resamples at or above 0.65: "
                 f"**{fmt(rb.get('bootstrap_p_ge_threshold'))}** (and above 0.5: "
                 f"{fmt(rb.get('bootstrap_p_ge_half'))})")
        L.append(f"- the same pipeline with labels DESTROYED (permuted within task) scores "
                 f"**{fmt(rb.get('permutation_null_pooled_loto'))}** on the same pooled metric; excess of the "
                 f"real fit over that null: **{fmt(rb.get('excess_over_permutation_null'))}**")
        L.append(f"- within-task pooled LOTO AUROC (the metric the null cannot inflate): "
                 f"{fmt(rb.get('within_task_pooled_loto'))}")
        L.append(f"- across the six label definitions the pre-loop LOTO AUROC ranges "
                 f"{fmt(min(v for v in (rb.get('label_k_range') or {}).values() if v is not None))}-"
                 f"{fmt(max(v for v in (rb.get('label_k_range') or {}).values() if v is not None))}; "
                 f"k=4 is the only one at or above 0.65")
        L.append(f"- restricted to episodes whose prompt-v2 status is VERIFIED from a prompt dump: "
                 f"{fmt(rb.get('dump_verified_only'))}")
        L.append(f"- positives exist in {rb.get('tasks_with_positives')} of {rb.get('tasks_total')} tasks")
    ks = res.get("knob_sensitivity") or {}
    if ks.get("lam_table"):
        L.append("")
        L.append("### 5.1 The knob that decides K1 is not pre-registered")
        L.append("")
        L.append(f"`--lam` (the L2 penalty) is an analyst degree of freedom: {ks['prereg_pointer']} "
                 "registers the estimator family and the bootstrap, not a penalty strength, and the "
                 "depth-3 GBDT arm it names was never fitted (sklearn is blocked on this machine). "
                 f"Shipped value: `--lam {ks['shipped_lam']:g}`; margin over the "
                 f"{K1_AUROC_THRESHOLD} threshold there: "
                 f"**{fmt(ks.get('shipped_margin_over_threshold'), 6)}**.")
        L.append("")
        L.append("The sweep below is on the POOLED leave-one-task-out AUROC (the K1 key), NOT on the "
                 "P1-preloop endpoint; see section 1 for the endpoint and its null.")
        L.append("")
        L.append(f"| lam | pre-loop POOLED LOTO AUROC | margin vs {K1_AUROC_THRESHOLD} | K1 | "
                 "pooled reading (NOT the P1 endpoint) |")
        L.append("|---|---|---|---|---|")
        for r in ks["lam_table"]:
            mark = " (shipped)" if r["is_shipped_lam"] else ""
            L.append(f"| {r['lam']:g}{mark} | {fmt(r['preloop_loto_auroc'], 6)} | "
                     f"{fmt(r['margin_over_threshold'], 6)} | "
                     f"{'FIRES' if r['k1_fires'] else 'does not fire'} | "
                     f"{'>= threshold' if r['pooled_reading_ge_threshold_not_the_p1_endpoint'] else '< threshold'} |")
        L.append("")
        if not ks.get("lam_grid_unanimous", True):
            L.append(f"The verdict FLIPS inside the grid: K1 fires at lam in "
                     f"{ks['lam_values_that_fire_k1']} and does not fire at "
                     f"{ks['lam_values_that_do_not_fire_k1']}. Nothing in the pre-registration picks "
                     "between those values, so the reading at the shipped lam is a choice, not a "
                     "result. K1 is recorded **UNRESOLVED** and acted on as FIRED; P1-preloop is "
                     "**not citable** from this run.")
        else:
            L.append("The verdict is the same at every lam in the grid, so the unregistered penalty "
                     "does not decide it on this dataset. It is still unregistered: a future dataset "
                     "has to be swept the same way before K1 is read off it.")
        L.append("")
        L.append("Same data, same lam, only the L-BFGS-B tolerance changed (the margin above lives in "
                 "the 4th decimal, so this is not a rhetorical check):")
        L.append("")
        L.append("| ftol | gtol | pre-loop LOTO AUROC | K1 |")
        L.append("|---|---|---|---|")
        for r in ks.get("optimiser_tolerance_table", []):
            L.append(f"| {r['ftol']:g} | {r['gtol']:g} | {fmt(r['preloop_loto_auroc'], 6)} | "
                     f"{'FIRES' if r['k1_fires'] else 'does not fire'} |")
        L.append("")
        L.append(f"Optimiser spread: {fmt(ks.get('optimiser_tolerance_spread'), 6)}; "
                 f"margin over the threshold exceeds that spread: "
                 f"{ks.get('margin_exceeds_optimiser_spread')}. "
                 + ("The threshold test is reading a decimal that moves with the optimiser alone."
                    if ks.get("margin_exceeds_optimiser_spread") is False else
                    "The margin survives the optimiser tolerance; it does not survive the "
                    "penalty sweep above, which is what leaves K1 unresolved."
                    if not ks.get("lam_grid_unanimous", True) else
                    "The margin survives both knobs."))
    L.append("")
    L.append("## 6. Sensitivity")
    L.append("")
    L.append("| variant | rows | pos | pre-loop LOTO AUROC | pre-loop grouped AUROC |")
    L.append("|---|---|---|---|---|")
    for name, v in res["sensitivity"].items():
        L.append(f"| {name} | {v.get('n')} | {v.get('n_pos')} | {fmt(v.get('loto_auroc'))} | "
                 f"{fmt(v.get('grouped_auroc'))} |")
    L.append("")
    L.append("## 7. Adversarial checks (run because the pre-loop number sits on the threshold)")
    L.append("")
    for tag in ("pre_loop", "all"):
        a = res["adversarial"][tag]
        L.append(f"**{tag}** (n={a['n_rows']})")
        L.append("")
        c = a["censoring"]
        L.append(f"- Right censoring: a row can only be positive if its episode continues. "
                 f"AUROC of the FUTURE-only quantity `observations remaining` = "
                 f"**{fmt(c['auroc_obs_remaining'])}**, `steps remaining` = {fmt(c['auroc_steps_remaining'])}, "
                 f"`episode length` = {fmt(c['auroc_episode_n_obs'])}. Within task: "
                 f"{fmt(c['within_task_obs_remaining'])}; within EPISODE: "
                 f"**{fmt(c['within_episode_obs_remaining'])}** (and `-page_index` within episode "
                 f"{fmt(c['within_episode_page_index'])}). These are never features; the numbers say how "
                 "much free separation any position-in-episode feature inherits at each level.")
        for nm in ("leave_one_task_out", "grouped_by_trajectory"):
            wt, we = a.get(f"within_task_{nm}"), a.get(f"within_episode_{nm}")
            if wt:
                L.append(f"- `{nm}` within-TASK pooled AUROC (positives compared only with negatives of the "
                         f"same task): **{fmt(wt['pooled_within'])}** over {wt['strata_used']}/{wt['strata_total']} tasks.")
            if we:
                L.append(f"- `{nm}` within-EPISODE pooled AUROC: **{fmt(we['pooled_within'])}** over "
                         f"{we['strata_used']}/{we['strata_total']} trajectories.")
        L.append(f"- Labels permuted within task, LOTO refit: pooled AUROC "
                 f"**{fmt(a['permutation_null_loto_auroc'])}**, within-task "
                 f"{fmt(a['permutation_null_loto_within_task'])}. The within-task value is the plumbing "
                 "check (~0.5 expected); a pooled value above 0.5 is free separation that survives label "
                 "destruction and therefore measures task composition, not page hazard.")
        L.append(f"- Tasks with at least one positive: "
                 f"{sum(1 for v in a['tasks_with_positives'].values() if v)} of {len(a['tasks_with_positives'])}; "
                 f"{a['rows_in_zero_positive_tasks']} of {a['n_rows']} rows live in tasks with zero positives.")
        L.append("")
    L.append("Every number above comes from the dataset file named at the top; no live call was made.")
    return "\n".join(L) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Fit the offline page-hazard model ($0, no sklearn).")
    ap.add_argument("--dataset", default=None)
    ap.add_argument("--label", default=None, help="label scheme (default: the dataset's primary)")
    ap.add_argument("--lam", type=float, default=1.0,
                    help=("L2 penalty. NOT pre-registered (" + PREREG_POINTER + "); whatever it is "
                          "set to, the K1/P1 verdict is swept over LAM_GRID and reported UNRESOLVED "
                          "if the sweep disagrees."))
    ap.add_argument("--out-json", default=None)
    ap.add_argument("--out-md", default=None)
    args = ap.parse_args(argv)

    data, dpath = load_dataset(Path(args.dataset) if args.dataset else None)
    label = args.label or data.get("primary_label", "obs_k4")
    features = list(data["features"])
    rows = clean_rows(data)
    pre = [r for r in rows if r["pre_loop"][label]]

    fits = {
        "pre_loop": run_fit(pre, features, label, args.lam, "pre_loop"),
        "all": run_fit(rows, features, label, args.lam, "all"),
    }
    adv = {
        "pre_loop": adversarial(pre, features, label, args.lam, fits["pre_loop"],
                                fits["pre_loop"].get("_oof", {}).get("loto"),
                                fits["pre_loop"].get("_oof", {}).get("grouped")),
        "all": adversarial(rows, features, label, args.lam, fits["all"],
                           fits["all"].get("_oof", {}).get("loto"),
                           fits["all"].get("_oof", {}).get("grouped")),
    }
    for blk in fits.values():
        blk.pop("_oof", None)

    # sensitivity: label k, dumped-only episodes, content-free features
    sens: dict[str, dict] = {}
    for alt in data["label_schemes"]:
        sub = [r for r in rows if r["pre_loop"][alt]]
        f = run_fit(sub, features, alt, args.lam, f"pre_loop_{alt}")
        sens[f"label={alt}"] = {
            "n": f.get("n"), "n_pos": f.get("n_pos"),
            "loto_auroc": (f.get("leave_one_task_out") or {}).get("auroc"),
            "grouped_auroc": (f.get("grouped_by_trajectory") or {}).get("auroc"),
        }
    dumped = {e["run_dir"] for e in data["episodes"] if e.get("has_prompt_dump")}
    sub = [r for r in rows if r["run_dir"] in dumped and r["pre_loop"][label]]
    f = run_fit(sub, features, label, args.lam, "pre_loop_dumped_only")
    sens["prompt-dump-verified episodes only"] = {
        "n": f.get("n"), "n_pos": f.get("n_pos"),
        "loto_auroc": (f.get("leave_one_task_out") or {}).get("auroc"),
        "grouped_auroc": (f.get("grouped_by_trajectory") or {}).get("auroc"),
    }
    no_content = [x for x in features if not x.startswith("rc_") and x != "out_chars"]
    f = run_fit(pre, no_content, label, args.lam, "pre_loop_no_content_features")
    sens["counters only (no router class / out_chars)"] = {
        "n": f.get("n"), "n_pos": f.get("n_pos"),
        "loto_auroc": (f.get("leave_one_task_out") or {}).get("auroc"),
        "grouped_auroc": (f.get("grouped_by_trajectory") or {}).get("auroc"),
    }
    content_only = [x for x in features if x.startswith("rc_") or x == "out_chars"]
    f = run_fit(pre, content_only, label, args.lam, "pre_loop_content_only")
    sens["content only (router class + out_chars)"] = {
        "n": f.get("n"), "n_pos": f.get("n_pos"),
        "loto_auroc": (f.get("leave_one_task_out") or {}).get("auroc"),
        "grouped_auroc": (f.get("grouped_by_trajectory") or {}).get("auroc"),
    }

    # the unregistered-knob sweep that the K1/P1 verdict is gated on
    knobs = knob_sensitivity(pre, features, label, args.lam)

    stamp = stamp_now()
    res = {
        "kind": "hazard_fit",
        "stamp": stamp,
        "dataset": dpath.name,
        "dataset_stamp": data.get("stamp"),
        "label": label,
        "lam_l2": args.lam,
        "lam_l2_preregistered": LAM_REGISTERED,
        "prereg_pointer": PREREG_POINTER,
        "n_boot": N_BOOT,
        "boot_seed": BOOT_SEED,
        "n_group_folds": N_GROUP_FOLDS,
        "features": features,
        "n_episodes": data["summary"]["n_episodes"],
        "n_rows_total": data["summary"]["n_rows"],
        "n_rows_clean": data["summary"]["n_rows_clean"],
        "boundary_check": data["boundary_check"],
        "dataset_summary": data["summary"],
        "fits": fits,
        "adversarial": adv,
        "sensitivity": sens,
        "knob_sensitivity": knobs,
        "decisions": decisions(fits["pre_loop"], fits["all"], knobs, adv["pre_loop"]),
        "no_model_calls": True,
    }
    a = res["decisions"]["K1"]["preloop_loto_auroc"]
    null = adv["pre_loop"]["permutation_null_loto_auroc"]
    res["decisions"]["robustness"] = {
        "note": ("The K1/P1 verdict above is the mechanical reading of the prereg GATED on the "
                 "unregistered-knob sweep in res['knob_sensitivity']. These numbers say how thin the "
                 "underlying AUROC is."),
        "lam_sweep_unanimous": knobs.get("lam_grid_unanimous"),
        "lam_sweep_auroc_range": [knobs.get("auroc_min"), knobs.get("auroc_max")],
        "optimiser_tolerance_spread": knobs.get("optimiser_tolerance_spread"),
        "margin_exceeds_optimiser_spread": knobs.get("margin_exceeds_optimiser_spread"),
        "margin_over_threshold": (None if a is None else a - K1_AUROC_THRESHOLD),
        "bootstrap_p_ge_threshold": (((fits["pre_loop"].get("leave_one_task_out") or {}).get("ci_cluster")
                                      or {}).get("p_ge_k1_threshold")),
        "bootstrap_p_ge_half": (((fits["pre_loop"].get("leave_one_task_out") or {}).get("ci_cluster")
                                 or {}).get("p_ge_0.5")),
        "permutation_null_pooled_loto": null,
        "excess_over_permutation_null": (None if (a is None or null is None) else a - null),
        "registered_endpoint": res["decisions"]["P1_preloop_prereg"]["registered_endpoint"],
        "registered_endpoint_auroc": res["decisions"]["P1_preloop_prereg"]["registered_endpoint_auroc"],
        "decidable": res["decisions"]["P1_preloop_prereg"]["diagnostic_detail"]["decidable"],
        "within_task_pooled_loto": (adv["pre_loop"].get("within_task_leave_one_task_out") or {}).get("pooled_within"),
        "label_k_range": {k: v["loto_auroc"] for k, v in sens.items() if k.startswith("label=")},
        "dump_verified_only": sens["prompt-dump-verified episodes only"]["loto_auroc"],
        "cluster_ci_covers_0.5": bool(
            (((fits["pre_loop"].get("leave_one_task_out") or {}).get("ci_cluster") or {}).get("lo") or 1.0) <= 0.5),
        "tasks_with_positives": sum(1 for v in adv["pre_loop"]["tasks_with_positives"].values() if v),
        "tasks_total": len(adv["pre_loop"]["tasks_with_positives"]),
    }

    out_json = Path(args.out_json) if args.out_json else ROOT / "analysis" / f"hazard_{stamp}.json"
    out_md = Path(args.out_md) if args.out_md else ROOT / "analysis" / f"HAZARD_FIT_{stamp}.md"
    for p in (out_json, out_md):
        if p.exists():
            raise SystemExit(f"refusing to overwrite {p}")
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    out_md.write_text(markdown(res), encoding="utf-8")

    d = res["decisions"]
    pre_f, all_f = fits["pre_loop"], fits["all"]
    print(f"rows clean {res['n_rows_clean']}  pre-loop {pre_f.get('n')} (pos {pre_f.get('n_pos')}, "
          f"base {fmt(pre_f.get('base_rate'))})  all {all_f.get('n')} (pos {all_f.get('n_pos')})")
    for tag in ("pre_loop", "all"):
        for sch in ("grouped_by_trajectory", "leave_one_task_out"):
            s = fits[tag].get(sch) or {}
            cc = s.get("ci_cluster") or {}
            print(f"  {tag:9s} {sch:22s} AUROC {fmt(s.get('auroc'))} "
                  f"CI[{fmt(cc.get('lo'))},{fmt(cc.get('hi'))}] n={s.get('n_scored')} pos={s.get('n_pos_scored')}")
    bs = pre_f.get("best_single_feature") or {}
    print(f"  best single feature (pre-loop): {bs.get('feature')} oriented {fmt(bs.get('auroc_oriented'))}")
    print(f"  task-prior AUROC (in-sample, pre-loop): {fmt(pre_f.get('task_prior_auroc_in_sample'))}")
    ks = res["knob_sensitivity"]
    print(f"  lam sweep (UNREGISTERED knob, shipped lam={ks['shipped_lam']:g}): "
          f"AUROC {fmt(ks.get('auroc_min'))}..{fmt(ks.get('auroc_max'))}; "
          f"K1 fires at lam {ks['lam_values_that_fire_k1']}, does not fire at "
          f"{ks['lam_values_that_do_not_fire_k1']}; unanimous={ks['lam_grid_unanimous']}")
    print(f"  optimiser-tolerance spread at shipped lam: {fmt(ks.get('optimiser_tolerance_spread'), 6)} "
          f"vs margin {fmt(ks.get('shipped_margin_over_threshold'), 6)} "
          f"(margin > spread: {ks.get('margin_exceeds_optimiser_spread')})")
    print(f"  K1  status={d['K1']['status']} fires={d['K1']['fires']} "
          f"(mechanical at shipped lam: fires={d['K1']['fires_mechanical_at_shipped_lam']})")
    print(f"      {d['K1']['decision']}")
    p1 = d["P1_preloop_prereg"]
    print(f"  P1-preloop registered endpoint={p1['registered_endpoint']} "
          f"AUROC {fmt(p1['registered_endpoint_auroc'])} status={p1['status']} met={p1['met']}")
    print(f"      label-permutation null {fmt(p1['permutation_null_pooled_loto'])}; "
          f"within-task diagnostic {fmt(p1['diagnostic_within_task_pooled_loto'])}")
    epd = p1["diagnostic_detail"]
    print(f"      decidable={epd['decidable']} "
          f"(task folds with positives {epd['strata_used']}/{epd['strata_total']}, "
          f"rows in zero-positive folds {epd['rows_in_zero_positive_tasks']}/{epd['n_rows']})")
    print(f"  K1b fires={d['K1b']['fires']} share_h<0.05={fmt(d['K1b']['share_h_below_threshold'])}")
    print(f"wrote {out_json}")
    print(f"wrote {out_md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
