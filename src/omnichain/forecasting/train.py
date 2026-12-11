"""Train and evaluate the demand forecasting model.

    omnichain-train            # backtest, then fit on all data and save
    omnichain-train --plot     # also save models/backtest.png

Evaluation is a rolling-origin backtest: pretend it is 84, 56 and 28 days ago,
train only on data up to that day, forecast the next 28 days, and compare with
what actually sold. The model is compared with two baselines a planner might
use instead:

    moving_avg_28     flat average of the last 28 days (what the original
                      blueprint's "daily_sales_velocity" amounts to)
    seasonal_naive    same weekday in the most recent week before the forecast

Metric: WAPE = sum(|actual - forecast|) / sum(actual). Lower is better. It is
used instead of MAPE because MAPE blows up on low-volume days.

Outputs in models/:
    demand_model.joblib   fitted model + metadata
    metrics.json          backtest results (overall and per SKU)
    backtest.png          (with --plot) actual vs forecast for the last fold
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

from omnichain.forecasting.models import FAMILIES, GBM_GRID, LABELS, Forecaster, fit, gbm, is_big, predict

from omnichain import config
from omnichain.db import connect, database_exists
from omnichain.forecasting.features import (
    FEATURE_COLUMNS,
    H,
    build_features,
    complete_grid,
    sku_code_map,
)

MODEL_FILE = "demand_model.joblib"
METRICS_FILE = "metrics.json"


def load_sales(path: Path | None = None) -> pd.DataFrame:
    """Complete days of sales (today's live sales are still coming in), with one-off spikes replaced
    by their normal value where a person marked them (anomalies.py)."""
    with connect(path) as conn:
        df = pd.read_sql_query("SELECT sku_id, sale_date, units FROM daily_sales WHERE sale_date < ?", conn,
                               params=(config.today().isoformat(),))
        return apply_adjustments(conn, df)


def apply_adjustments(conn, df: pd.DataFrame) -> pd.DataFrame:
    from omnichain.services.anomalies import adjustments
    adj = adjustments(conn)
    if adj and not df.empty:
        keys = list(zip(df["sku_id"], df["sale_date"]))
        df = df.copy()
        df["units"] = [adj.get(k, u) for k, u in zip(keys, df["units"])]
    return df


def make_model(max_iter: int = 300, learning_rate: float = 0.05, seed: int = 42) -> HistGradientBoostingRegressor:
    """The original single model (kept for `--quick` and as one of the tuned candidates)."""
    return gbm(learning_rate=learning_rate, max_iter=max_iter)


def wape(actual: np.ndarray, pred: np.ndarray) -> float:
    total = float(np.sum(actual))
    return float(np.sum(np.abs(actual - pred)) / total) if total > 0 else float("nan")


def _score(actual: np.ndarray, pred: np.ndarray) -> dict:
    return {
        "wape": round(wape(actual, pred), 4),
        "mae": round(float(np.mean(np.abs(actual - pred))), 3),
        "bias_pct": round(float((np.sum(pred) - np.sum(actual)) / max(np.sum(actual), 1) * 100), 2),
    }


def _baselines(feat: pd.DataFrame, origin: pd.Timestamp, test: pd.DataFrame) -> dict[str, np.ndarray]:
    hist = feat[(feat["sale_date"] <= origin) & (feat["sale_date"] > origin - timedelta(days=28))]
    ma = hist.groupby("sku_id")["units"].mean()
    lookup = feat.set_index(["sku_id", "sale_date"])["units"]
    h = (test["sale_date"] - origin).dt.days
    ref_dates = test["sale_date"] - pd.to_timedelta(7 * np.ceil(h / 7), unit="D")
    snaive = [lookup.get((s, d), np.nan) for s, d in zip(test["sku_id"], ref_dates)]
    return {
        "moving_avg_28": test["sku_id"].map(ma).to_numpy(dtype=float),
        "seasonal_naive": np.asarray(snaive, dtype=float),
    }


def _candidates(quick: bool, n_rows: int | None = None, n_skus: int | None = None) -> dict:
    grid = GBM_GRID[:1] if quick else GBM_GRID
    cands = {f"gbm#{i}": (lambda p=p: gbm(**p, n_rows=n_rows, n_skus=n_skus)) for i, p in enumerate(grid)}
    if not quick:
        cands.update({name: (lambda f=f: f(n_rows=n_rows)) for name, f in FAMILIES.items()})
    return cands


def _window(feat: pd.DataFrame, trainable: pd.DataFrame, origin) -> tuple[pd.DataFrame, pd.DataFrame]:
    tr = trainable[trainable["sale_date"] <= origin]
    test = trainable[(trainable["sale_date"] > origin) & (trainable["sale_date"] <= origin + timedelta(days=H))].copy()
    for name, values in _baselines(feat, origin, test).items():
        test[name] = values
    test["fold_origin"] = origin.date().isoformat()
    return tr, test


def _run_windows(feat: pd.DataFrame, trainable: pd.DataFrame, origins: list, cands: dict, quantiles: dict | None = None,
                 frames: dict | None = None):
    """Fit every candidate on data up to each origin and forecast the next H days.
    `frames` (origin -> frame) lets a later round add columns to windows already scored."""
    frames = frames if frames is not None else {}
    for origin in origins:
        tr, fresh = _window(feat, trainable, origin)
        test = frames.setdefault(origin, fresh)
        X, y = tr[FEATURE_COLUMNS], tr["units"]
        for name, make in {**cands, **(quantiles or {})}.items():
            if name not in test:
                test[name] = predict(fit(make(), X, y), test[FEATURE_COLUMNS])
    return pd.concat([frames[o] for o in origins], ignore_index=True)


def _halving(feat: pd.DataFrame, trainable: pd.DataFrame, origins: list, cands: dict) -> tuple[pd.DataFrame, list[str], dict]:
    """Successive halving for the boosted-tree settings: every setting is scored on the latest validation
    window; only the best half are fitted on the other windows. Other families run on every window."""
    gbms = [n for n in cands if n.startswith("gbm#")]
    others = {n: m for n, m in cands.items() if n not in gbms}
    frames: dict = {}
    first = _run_windows(feat, trainable, origins[-1:], {n: cands[n] for n in gbms}, frames=frames)
    first_round = {n: round(_wape_of(first, n), 4) for n in gbms}
    keep = sorted(gbms, key=first_round.get)[: max(1, len(gbms) // 2)]
    val = _run_windows(feat, trainable, origins, {**{n: cands[n] for n in keep}, **others}, frames=frames)
    return val, keep + list(others), {"first_round": first_round, "kept": keep}


def _wape_of(df: pd.DataFrame, col: str) -> float:
    return wape(df["units"].to_numpy(), df[col].to_numpy())


def choose(val: pd.DataFrame, names: list[str]) -> dict:
    """Pick the model on the validation weeks only: best tuned boosted trees, best of each family,
    then the best single model or average of the top 2-3, plus per-product routing."""
    scores = {n: _wape_of(val, n) for n in names}
    gbms = sorted((n for n in names if n.startswith("gbm#")), key=scores.get)
    family_best = {"gbm": gbms[0], **{f: f for f in FAMILIES if f in names}}
    ranked = sorted(family_best.values(), key=scores.get)
    options = {(n,): scores[n] for n in ranked}
    for k in (2, 3):
        if len(ranked) >= k:
            blend = tuple(ranked[:k])
            val["_b"] = val[list(blend)].mean(axis=1)
            options[blend] = _wape_of(val, "_b")
    blend = list(min(options, key=options.get))
    val["_blend"] = val[blend].mean(axis=1)
    routes = {}
    for sku, g in val.groupby("sku_id"):
        mine = _wape_of(g, "_blend")
        best = min(ranked, key=lambda n: _wape_of(g, n))
        if best not in blend or len(blend) > 1:
            if _wape_of(g, best) < mine * 0.9:   # clearly better (10%+) for this product
                routes[sku] = best
    return {"scores": {n: round(v, 4) for n, v in scores.items()}, "family_best": family_best, "blend": blend,
            "blend_wape": round(options[tuple(blend)], 4), "routes": routes,
            "options": {" + ".join(k): round(v, 4) for k, v in options.items()}}


def _apply(test: pd.DataFrame, choice: dict) -> np.ndarray:
    out = np.array(test[choice["blend"]].mean(axis=1), dtype=float, copy=True)   # writable copy
    for sku, name in choice["routes"].items():
        m = (test["sku_id"] == sku).to_numpy()
        out[m] = test.loc[m, name].to_numpy()
    return out


def _uncertainty(test: pd.DataFrame) -> dict:
    """Per product, how far off the forecast was over d-day spans (d = 1..28): the spread the
    safety buffer must cover. Uses only the test weeks, i.e. weeks the model never saw."""
    out = {}
    for sku, g in test.groupby("sku_id"):
        sd = {}
        for d in (1, 3, 5, 7, 10, 14, 21, 28):
            errs = []
            for _, f in g.groupby("fold_origin"):
                e = (f.sort_values("sale_date")["units"] - f.sort_values("sale_date")["model"]).to_numpy()
                if len(e) >= d:
                    s = np.convolve(e, np.ones(d), mode="valid")
                    errs.extend(s.tolist())
            if len(errs) >= 3:
                sd[str(d)] = round(float(np.std(errs, ddof=1)), 2)
        out[sku] = {"error_sd_by_days": sd, "mean_daily_units": round(float(g["units"].mean()), 2)}
    return out


def backtest(feat: pd.DataFrame, folds: int = 3, quick: bool = False, **_ignored) -> tuple[dict, pd.DataFrame, dict]:
    """Model tournament with an honest split:

    1. validation weeks (the `folds` 4-week windows before the test weeks): every candidate is
       fitted and scored; the pick (one model, or an average of the best 2-3, plus per-product
       routing) is made here
    2. test weeks (the latest `folds` windows): only the pick is judged, next to every family
       and the baselines, so the reported accuracy is on weeks no choice was made on
    Returns (metrics, last test window, choice)."""
    last = feat.loc[feat["units"].notna(), "sale_date"].max()
    trainable = feat[feat["lag_28"].notna() & feat["units"].notna()]
    n_rows, n_skus = len(trainable), int(trainable["sku_id"].nunique())
    big = is_big(n_rows)
    cands = _candidates(quick, n_rows, n_skus)
    started = time.perf_counter()
    val_origins = [last - timedelta(days=H * k) for k in range(2 * folds, folds, -1)]
    halving = None
    if big and not quick:
        val, names, halving = _halving(feat, trainable, val_origins, cands)
    else:
        val, names = _run_windows(feat, trainable, val_origins, cands), list(cands)
    choice = choose(val, names)
    tuning_seconds = round(time.perf_counter() - started, 1)

    needed = sorted(set(choice["family_best"].values()))
    best_gbm = GBM_GRID[int(choice["family_best"]["gbm"].split("#")[1])]
    qmodels = {"p10": lambda: gbm(**best_gbm, loss="quantile", quantile=0.1, n_rows=n_rows, n_skus=n_skus),
               "p90": lambda: gbm(**best_gbm, loss="quantile", quantile=0.9, n_rows=n_rows, n_skus=n_skus)}
    test = _run_windows(feat, trainable, [last - timedelta(days=H * k) for k in range(folds, 0, -1)],
                        {n: cands[n] for n in needed}, qmodels)
    test["model"] = _apply(test, choice)
    # the quantile band is centred on the chosen forecast (keeps its width, never crosses it)
    test["p10"] = np.minimum(test["p10"], test["model"])
    test["p90"] = np.maximum(test["p90"], test["model"])

    methods = ["model", "moving_avg_28", "seasonal_naive"]
    overall = {m: _score(test["units"].to_numpy(), test[m].to_numpy()) for m in methods}
    per_sku = {sku: {m: round(wape(g["units"].to_numpy(), g[m].to_numpy()), 4) for m in methods}
               for sku, g in test.groupby("sku_id")}
    per_fold = {o: {m: round(wape(g["units"].to_numpy(), g[m].to_numpy()), 4) for m in methods}
                for o, g in test.groupby("fold_origin")}
    leaderboard = [{"name": n, "label": LABELS.get(n.split("#")[0], n), "family": n.split("#")[0],
                    "validation_wape": choice["scores"][n], "test_wape": round(_wape_of(test, n), 4)} for n in needed]
    leaderboard += [{"name": "model", "label": "Chosen: " + " + ".join(LABELS[n.split("#")[0]] for n in choice["blend"]),
                     "family": "chosen", "validation_wape": choice["blend_wape"], "test_wape": overall["model"]["wape"]}]
    leaderboard += [{"name": b, "label": LABELS[b], "family": "baseline", "validation_wape": round(_wape_of(val, b), 4),
                     "test_wape": overall[b]["wape"]} for b in ("moving_avg_28", "seasonal_naive")]
    leaderboard.sort(key=lambda r: r["test_wape"])
    inside = ((test["units"] >= np.floor(test["p10"])) & (test["units"] <= np.ceil(test["p90"]))).mean()

    # Week by week (7-day blocks inside each 28-day window), for the accuracy page
    test["week"] = [(pd.Timestamp(o) + timedelta(days=1 + 7 * (((d - pd.Timestamp(o)).days - 1) // 7))).date().isoformat()
                    for o, d in zip(test["fold_origin"], test["sale_date"])]
    weekly = (test.groupby(["week", "sku_id"])[["units", "model", "moving_avg_28"]].sum().reset_index()
              .rename(columns={"units": "actual"}))
    weekly_rows = [{"week": r.week, "sku_id": r.sku_id, "actual": int(r.actual), "model": round(float(r.model), 1),
                    "moving_avg_28": round(float(r.moving_avg_28), 1)} for r in weekly.itertuples()]
    base = overall["moving_avg_28"]["wape"]
    metrics = {
        "folds": folds,
        "horizon_days": H,
        "overall": overall,
        "per_fold_wape": per_fold,
        "per_sku_wape": per_sku,
        "weekly": weekly_rows,
        "wape_improvement_vs_moving_avg_pct": round((base - overall["model"]["wape"]) / base * 100, 1),
        "tournament": {
            "candidates_tried": len(cands), "validation_windows": [o.date().isoformat() for o in val_origins],
            "chosen": {"blend": choice["blend"], "routes": choice["routes"],
                       "label": " + ".join(LABELS[n.split("#")[0]] for n in choice["blend"])},
            "gbm_settings": best_gbm, "leaderboard": leaderboard, "options": choice["options"],
            "tuning_seconds": tuning_seconds, "quick": quick,
            "scale": {"mode": "scalable" if big else "full", "training_rows": n_rows, "products": n_skus,
                      "methods": (["successive halving of the boosted-tree settings", "early stopping",
                                   "forest trees on row samples"] if big else []),
                      "halving": halving},
        },
        "interval": {"low": "p10", "high": "p90", "coverage_pct": round(float(inside) * 100, 1),
                     "meaning": "share of test days whose sales fell inside the forecast range (target about 80%)"},
        "uncertainty": _uncertainty(test),
    }
    last_fold = test[test["fold_origin"] == test["fold_origin"].max()]
    return metrics, last_fold, choice


def train(path: Path | None = None, folds: int = 3, plot: bool = False, out_dir: Path | None = None,
          quick: bool = False, **_ignored) -> dict:
    out_dir = out_dir or config.models_dir()
    out_dir.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()

    grid = complete_grid(load_sales(path))
    codes = sku_code_map(grid["sku_id"])
    feat = build_features(grid, codes)

    metrics, last_fold, choice = backtest(feat, folds=folds, quick=quick)

    trainable = feat[feat["lag_28"].notna() & feat["units"].notna()]
    X, y = trainable[FEATURE_COLUMNS], trainable["units"]
    n_rows, n_skus = len(trainable), int(trainable["sku_id"].nunique())
    cands = _candidates(quick, n_rows, n_skus)
    needed = sorted(set(choice["blend"]) | set(choice["routes"].values()))
    members = {n: fit(cands[n](), X, y) for n in needed}
    best_gbm = metrics["tournament"]["gbm_settings"]
    quantiles = {"p10": fit(gbm(**best_gbm, loss="quantile", quantile=0.1, n_rows=n_rows, n_skus=n_skus), X, y),
                 "p90": fit(gbm(**best_gbm, loss="quantile", quantile=0.9, n_rows=n_rows, n_skus=n_skus), X, y)}
    forecaster = Forecaster(members, choice["blend"], {codes[s]: n for s, n in choice["routes"].items()})
    trained_through = trainable["sale_date"].max().date().isoformat()

    joblib.dump(
        {
            "model": forecaster,
            "quantiles": quantiles,
            "feature_columns": FEATURE_COLUMNS,
            "sku_codes": codes,
            "trained_through": trained_through,
            "horizon_days": H,
            "uncertainty": metrics["uncertainty"],
            "created_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        },
        out_dir / MODEL_FILE,
        compress=3,   # trees compress well: about 6 MB instead of about 28
    )
    metrics.update(
        trained_through=trained_through,
        training_rows=int(len(trainable)),
        skus=sorted(codes),
        train_seconds=round(time.perf_counter() - started, 2),
        model_description=forecaster.describe(),
        model_params=best_gbm,
    )
    (out_dir / METRICS_FILE).write_text(json.dumps(metrics, indent=2))
    if plot:
        _plot(last_fold, out_dir / "backtest.png")
    return metrics


def _plot(fold: pd.DataFrame, file: Path) -> None:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed; skipping plot (pip install -e .[dev])")
        return
    skus = sorted(fold["sku_id"].unique())
    if len(skus) > 6:   # big catalogues: show the six best sellers
        skus = sorted(fold.groupby("sku_id")["units"].sum().nlargest(6).index)
    fig, axes = plt.subplots(len(skus), 1, figsize=(9, 2.2 * len(skus)), sharex=True)
    for ax, sku in zip(np.atleast_1d(axes), skus):
        g = fold[fold["sku_id"] == sku]
        ax.fill_between(g["sale_date"], g["p10"], g["p90"], color="#2a6fdb", alpha=0.12, lw=0, label="Forecast range")
        ax.plot(g["sale_date"], g["units"], color="#222222", lw=1.6, label="Actual")
        ax.plot(g["sale_date"], g["model"], color="#2a6fdb", lw=1.6, label="Model")
        ax.plot(g["sale_date"], g["moving_avg_28"], color="#999999", lw=1.2, ls="--", label="28-day average")
        ax.set_title(sku, loc="left", fontsize=10)
        ax.spines[["top", "right"]].set_visible(False)
        ax.set_ylabel("units/day", fontsize=8)
    import matplotlib.dates as mdates
    last_ax = np.atleast_1d(axes)[-1]
    last_ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO))
    last_ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    np.atleast_1d(axes)[0].legend(loc="upper right", fontsize=8, frameon=False, ncol=3)
    fig.suptitle(f"Backtest: last {H} days, forecast made on {fold['fold_origin'].iloc[0]}", fontsize=11, x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(file, dpi=130)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Train the OmniChain demand forecasting model.")
    parser.add_argument("--folds", type=int, default=3, help="Backtest folds of 28 days (default 3)")
    parser.add_argument("--quick", action="store_true", help="Skip the model tournament: one boosted-tree model only")
    parser.add_argument("--plot", action="store_true", help="Save models/backtest.png (needs matplotlib)")
    args = parser.parse_args()
    if not database_exists():
        sys.exit("No database found. Run `omnichain-seed` first.")

    m = train(folds=args.folds, plot=args.plot, quick=args.quick)
    t = m["tournament"]
    print(f"Trained on {m['training_rows']:,} rows through {m['trained_through']} in {m['train_seconds']}s")
    print(f"Tried {t['candidates_tried']} candidates; chose: {m['model_description']}"
          + (f" (with product routes: {t['chosen']['routes']})" if t["chosen"]["routes"] else "") + "\n")
    print("Leaderboard on the test weeks (chosen on earlier weeks):")
    for r in t["leaderboard"]:
        print(f"  {r['label']:<48}{r['test_wape']:>7.1%}")
    print(f"\nForecast range (10-90%) held the actual sales on {m['interval']['coverage_pct']}% of test days.\n")
    print(f"Backtest ({m['folds']} folds x {m['horizon_days']} days)      WAPE     MAE   bias%")
    for name, s in m["overall"].items():
        print(f"  {name:<32}{s['wape']:>7.1%}{s['mae']:>8.2f}{s['bias_pct']:>8.1f}")
    print(f"\nModel improves WAPE by {m['wape_improvement_vs_moving_avg_pct']}% vs the 28-day moving average.")
    print(f"Saved to {config.models_dir()}")


if __name__ == "__main__":
    main()
