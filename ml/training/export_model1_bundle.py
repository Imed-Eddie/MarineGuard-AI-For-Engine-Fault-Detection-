"""Export the per-load Model 1 bundle (One-Class SVM, loads 40 and 75) for the web app.

Run from the repository root with the backend environment (scikit-learn 1.6.1):

    developement/backend/.venv/Scripts/python.exe ml/training/export_model1_bundle.py

Sources, both from Model1_OCSVM_Deux_Modeles_Final-Copy1.ipynb:
- Load 40: fitted here with the Cell 10 configuration (nu 0.05, gamma 0.005). Normal rows are split 80% fit /
  20% calibration per scenario, as in Cell 10. The threshold is the 15th percentile of decision_function on the
  calibration rows.
- Load 75: the pipeline saved by the notebook's joblib export (ml/models/anomaly_detection/model1.joblib). It is loaded unchanged and
  is not refitted. Its threshold is recomputed from the same calibration rows and checked against the notebook value.

Output: ml/artifacts/model1/model1_ocsvm_bundle.joblib and a readable *.metadata.json next to it.
The decision rule is anomaly (1) when decision_function(row) < threshold.
This script is not used by the web app at runtime.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import OneClassSVM

REQUIRED_SKLEARN = "1.6.1"
ROOT = Path(__file__).resolve().parents[2]
DATA_PATH = ROOT / "ml/models/anomaly_detection/data140_75.xls"
LOAD75_SOURCE = ROOT / "ml/models/anomaly_detection/model1.joblib"
SCHEMA_PATH = ROOT / "developement/backend/app/data/feature_schema.json"
OUT_DIR = ROOT / "ml/artifacts/model1"
OUT_PATH = OUT_DIR / "model1_ocsvm_bundle.joblib"
META_PATH = OUT_DIR / "model1_ocsvm_bundle.metadata.json"

LOADS = (40, 75)
PARAMS = {40: {"nu": 0.05, "gamma": 0.005}, 75: {"nu": 0.03, "gamma": 0.001}}
PERCENTILE = 15
# Row counts and notebook thresholds (Cell 10 / verified for load 75) used as consistency checks.
EXPECTED = {40: (9026, 2258, 16.7326), 75: (7893, 1974, 14.333700)}
NON_FEATURE_COLUMNS = {"Anomaly State", "Load_bin", "Scenario_ID", "Row_in_run", "Fault_Type", "label", "load", "scenario", "Scenario"}


def build_ocsvm(nu: float, gamma: float) -> Pipeline:
    """Same pipeline as Cell 10: median imputation, standard scaling, RBF One-Class SVM."""
    return Pipeline(
        [
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("ocsvm", OneClassSVM(kernel="rbf", nu=nu, gamma=gamma, cache_size=1000)),
        ]
    )


def split_normal(data: pd.DataFrame) -> tuple[pd.Index, pd.Index]:
    """80% fit / 20% calibration per scenario on normal rows (Cell 10), keeping run order when available."""
    normal = data[data["Anomaly State"] == 0]
    fit_idx, cal_idx = [], []
    for _, group in normal.groupby("Scenario_ID"):
        if "Row_in_run" in group.columns:
            group = group.sort_values("Row_in_run")
        n = len(group)
        if n == 1:
            fit_idx.extend(group.index)
            continue
        split = min(max(int(n * 0.8), 1), n - 1)
        fit_idx.extend(group.index[:split])
        cal_idx.extend(group.index[split:])
    return pd.Index(fit_idx), pd.Index(cal_idx)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    if sklearn.__version__ != REQUIRED_SKLEARN:
        raise SystemExit(f"Run with scikit-learn {REQUIRED_SKLEARN} (found {sklearn.__version__}).")

    df = pd.read_excel(DATA_PATH) if DATA_PATH.suffix == ".xlsx" else pd.read_csv(DATA_PATH)
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    feature_cols = [f["name"] for f in schema["features"]]
    numeric = [c for c in df.select_dtypes(include=np.number).columns if c not in NON_FEATURE_COLUMNS]
    if numeric != feature_cols:
        raise SystemExit("Feature columns of the dataset do not match feature_schema.json (names or order).")

    models: dict[int, dict] = {}
    load_meta: dict[str, dict] = {}
    for load in LOADS:
        data = df[df["Load_bin"] == load].copy()
        fit_idx, cal_idx = split_normal(data)
        expected_fit, expected_cal, expected_thr = EXPECTED[load]
        if (len(fit_idx), len(cal_idx)) != (expected_fit, expected_cal):
            raise SystemExit(f"Load {load}: split {len(fit_idx)}/{len(cal_idx)} differs from the notebook split.")
        X_fit = data.loc[fit_idx, feature_cols]
        X_cal = data.loc[cal_idx, feature_cols]

        if load == 40:
            pipe = build_ocsvm(**PARAMS[40])
            pipe.fit(X_fit)
            source = "fitted by this script with the Cell 10 configuration (load 40)"
        else:
            pipe = joblib.load(LOAD75_SOURCE)
            if not isinstance(pipe, Pipeline):
                raise SystemExit("model1.joblib is not a scikit-learn Pipeline.")
            ocsvm = pipe.named_steps["ocsvm"]
            if (ocsvm.nu, ocsvm.gamma) != (PARAMS[75]["nu"], PARAMS[75]["gamma"]):
                raise SystemExit("model1.joblib hyperparameters differ from Cell 10 for load 75.")
            if list(pipe.feature_names_in_) != feature_cols:
                raise SystemExit("model1.joblib feature order differs from feature_schema.json.")
            source = "ml/models/anomaly_detection/model1.joblib (notebook joblib export), loaded unchanged, not refitted"

        threshold = float(np.percentile(pipe.decision_function(X_cal), PERCENTILE))
        if abs(threshold - expected_thr) > 5e-5:
            raise SystemExit(f"Load {load}: threshold {threshold} differs from the notebook value {expected_thr}.")

        models[load] = {"model": pipe, "threshold": threshold}
        load_meta[str(load)] = {
            "model": "Pipeline(SimpleImputer median, StandardScaler, OneClassSVM rbf)",
            "nu": PARAMS[load]["nu"],
            "gamma": PARAMS[load]["gamma"],
            "percentile": PERCENTILE,
            "fit_normal_rows": int(len(fit_idx)),
            "calibration_normal_rows": int(len(cal_idx)),
            "threshold": threshold,
            "source": source,
        }

    bundle = {
        "version": "model1-ocsvm-per-load-v1",
        "model_type": "Calibrated One-Class SVM, one model per load",
        "feature_names": feature_cols,
        "loads": list(LOADS),
        "models": models,
        "sklearn_version": sklearn.__version__,
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, OUT_PATH)

    # Read the bundle back and check that it reproduces the stored thresholds on the calibration rows.
    check = joblib.load(OUT_PATH)
    for load in LOADS:
        assert check["models"][load]["threshold"] == models[load]["threshold"]

    meta = {
        "artifact": "ml/artifacts/model1/model1_ocsvm_bundle.joblib",
        "version": bundle["version"],
        "model_type": bundle["model_type"],
        "sklearn_version": sklearn.__version__,
        "decision_rule": "anomaly (1) when decision_function(row) < threshold",
        "feature_count": len(feature_cols),
        "feature_names": feature_cols,
        "training_data": {"file": "ml/models/anomaly_detection/data140_75.xls", "sha256": sha256(DATA_PATH)},
        "load75_source": {"file": "ml/models/anomaly_detection/model1.joblib", "sha256": sha256(LOAD75_SOURCE)},
        "loads": load_meta,
        "note": "Normal rows only. Thresholds come from calibration rows, not from validation on unseen faults.",
    }
    META_PATH.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {OUT_PATH}")
    for load in LOADS:
        print(f"load {load}: threshold {models[load]['threshold']:.6f}")


if __name__ == "__main__":
    main()
