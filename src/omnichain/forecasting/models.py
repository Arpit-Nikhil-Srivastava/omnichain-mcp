"""The candidate algorithms and the forecaster that gets saved.

Every candidate sees the same features (features.py) and is judged the same
way (train.py): a rolling backtest on weeks it never saw. The candidates cover
the main families a forecasting team would try:

    gbm          gradient-boosted trees with a Poisson loss (demand is a count),
                 tuned over learning rate, tree size and number of trees
    forest       random forest (averages many deep trees; robust, little tuning)
    extra_trees  extremely randomised trees (like a forest, more random splits)
    glm          Poisson regression on one-hot product/weekday + the numeric
                 features: a strong, explainable linear baseline

Scalable mode (more than SCALE_ROWS training rows, e.g. 60-200 products): the
same families, trained the way large catalogues are trained in practice:
    * boosted trees stop adding trees once a held-out 10% stops improving (early stopping)
    * forests grow each tree on a random sample of at most FOREST_SAMPLE_ROWS rows
      (bagging on subsamples): almost the same accuracy, several times faster
    * train.py tunes the boosted trees by successive halving (all settings on
      one window, only the best half go on to the other windows)

`Forecaster` is what gets saved: it can be one model, an average of several
(an ensemble), and route individual products to a different model when that
model was clearly better for them on the validation weeks.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import PoissonRegressor
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from omnichain.forecasting.features import FEATURE_COLUMNS

SEED = 42
SCALE_ROWS = 20_000          # above this many training rows, train in the scalable mode
FOREST_SAMPLE_ROWS = 20_000  # rows each forest tree sees in the scalable mode
CAT = ["sku_code", "dow"]
NUM = [c for c in FEATURE_COLUMNS if c not in CAT]

# Small, deliberate search space for the boosted trees (each is cheap to fit).
GBM_GRID = [
    {"learning_rate": 0.05, "max_iter": 300, "max_leaf_nodes": 15, "min_samples_leaf": 20},
    {"learning_rate": 0.03, "max_iter": 500, "max_leaf_nodes": 15, "min_samples_leaf": 20},
    {"learning_rate": 0.05, "max_iter": 300, "max_leaf_nodes": 31, "min_samples_leaf": 30},
    {"learning_rate": 0.1, "max_iter": 150, "max_leaf_nodes": 15, "min_samples_leaf": 40},
    {"learning_rate": 0.03, "max_iter": 400, "max_leaf_nodes": 7, "min_samples_leaf": 20},
    {"learning_rate": 0.05, "max_iter": 250, "max_leaf_nodes": 15, "min_samples_leaf": 60},
]


def is_big(n_rows: int | None) -> bool:
    return bool(n_rows) and n_rows > SCALE_ROWS


def gbm(learning_rate=0.05, max_iter=300, max_leaf_nodes=15, min_samples_leaf=20, loss="poisson", quantile=None,
        n_rows: int | None = None, n_skus: int | None = None):
    kw = {"quantile": quantile} if quantile is not None else {}
    if is_big(n_rows):
        kw.update(early_stopping=True, validation_fraction=0.1, n_iter_no_change=15)
    # product code as a category while there are few enough products for that (the trees' limit is 255)
    cat = [FEATURE_COLUMNS.index("sku_code")] if (n_skus or 0) <= 250 else None
    return HistGradientBoostingRegressor(
        loss=loss, learning_rate=learning_rate, max_iter=max_iter, max_leaf_nodes=max_leaf_nodes,
        min_samples_leaf=min_samples_leaf, l2_regularization=1.0,
        categorical_features=cat, random_state=SEED, **kw)


def _sample(n_rows: int | None) -> dict:
    return {"max_samples": min(1.0, FOREST_SAMPLE_ROWS / n_rows), "bootstrap": True} if is_big(n_rows) else {}


def forest(n_rows: int | None = None):
    return make_pipeline(SimpleImputer(strategy="median"),
                         RandomForestRegressor(n_estimators=120 if is_big(n_rows) else 200, min_samples_leaf=5,
                                               max_features=0.5, n_jobs=-1, random_state=SEED, **_sample(n_rows)))


def extra_trees(n_rows: int | None = None):
    return make_pipeline(SimpleImputer(strategy="median"),
                         ExtraTreesRegressor(n_estimators=150 if is_big(n_rows) else 250, min_samples_leaf=5,
                                             max_features=0.6, n_jobs=-1, random_state=SEED, **_sample(n_rows)))


def glm(alpha: float = 1e-3, n_rows: int | None = None):
    # big data: a little more regularisation and fewer solver steps (it gets there sooner and as well)
    if is_big(n_rows):
        alpha = 1e-2
    pre = ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="ignore"), [FEATURE_COLUMNS.index(c) for c in CAT]),
        ("num", make_pipeline(SimpleImputer(strategy="median"), StandardScaler()), [FEATURE_COLUMNS.index(c) for c in NUM]),
    ])
    return Pipeline([("pre", pre), ("model", PoissonRegressor(alpha=alpha, max_iter=300 if is_big(n_rows) else 1000))])


FAMILIES = {"forest": forest, "extra_trees": extra_trees, "glm": glm}

LABELS = {
    "gbm": "Gradient-boosted trees (Poisson)",
    "forest": "Random forest",
    "extra_trees": "Extra trees",
    "glm": "Poisson regression",
    "moving_avg_28": "28-day average",
    "seasonal_naive": "Same weekday last week",
}


def fit(model, X: pd.DataFrame, y: pd.Series):
    import warnings

    from sklearn.exceptions import ConvergenceWarning
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ConvergenceWarning)   # judged by the backtest, not by solver messages
        return model.fit(X.to_numpy(dtype=float), y.to_numpy(dtype=float))


def predict(model, X: pd.DataFrame) -> np.ndarray:
    return np.clip(model.predict(X.to_numpy(dtype=float)), 0, None)


class Forecaster:
    """What gets saved: an average of one or more fitted models, with optional per-product routing."""

    def __init__(self, members: dict, blend: list[str], routes: dict[int, str] | None = None):
        self.members = members          # name -> fitted estimator
        self.blend = blend              # names averaged for every product without a route
        self.routes = routes or {}      # sku_code -> name of the model to use instead

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        X = X[FEATURE_COLUMNS] if isinstance(X, pd.DataFrame) else pd.DataFrame(X, columns=FEATURE_COLUMNS)
        out = np.mean([predict(self.members[n], X) for n in self.blend], axis=0)
        if self.routes:
            codes = X["sku_code"].to_numpy()
            for code, name in self.routes.items():
                mask = codes == code
                if mask.any():
                    out[mask] = predict(self.members[name], X[mask])
        return out

    def describe(self) -> str:
        names = " + ".join(LABELS.get(n.split("#")[0], n) for n in self.blend)
        return names if len(self.blend) == 1 else f"average of {names}"
