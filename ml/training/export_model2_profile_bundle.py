"""Train and export the load-specific weighted-distance Model 2 described in modele_2_.ipynb.

The notebook's scenario chronology, purged 60/20/20 split, contiguous 20-row median windows,
train-only median imputation/RobustScaler, class median profiles, and engineered-feature weights
are retained. The input CSV and original experiment files are read only.
"""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.metrics import accuracy_score, balanced_accuracy_score, f1_score
from sklearn.preprocessing import RobustScaler

ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = ROOT.parent
DATA_PATH = ROOT / "models" / "fault_classification" / "dataset_model2_diagnosis.csv"
MODEL1_PATH = ROOT / "artifacts" / "model1" / "marine_engine_final_models.joblib"
OUTPUT_PATH = ROOT / "artifacts" / "model2" / "modele_2_profile_bundle.joblib"

LOADS = (40, 60, 75, 85)
WINDOW_SIZE = 20
PURGE_ROWS = 20
TRAIN_RATIO = 0.60
VALIDATION_RATIO = 0.20
TARGET = "Fault_Type"
SCENARIO = "Scenario_ID"
ROW = "Row_in_run"
LOAD = "Load_bin"
METADATA = {TARGET, SCENARIO, ROW, LOAD, "Source_ID", "_source_row_id", "index", "Unnamed: 0"}
ENGINEERED = (
    "Cylinder3_Exhaust_Temp_Imbalance",
    "Cylinder3_Pressure_Imbalance",
    "Cylinder3_Indicated_Work_Imbalance",
    "Cylinder3_Effective_Work_Imbalance",
)
ENGINEERING_INPUTS = {
    ENGINEERED[0]: ("No.3 Exh.Gas Temp.", "No.1 Exh.Gas Temp.", "No.2 Exh.Gas Temp."),
    ENGINEERED[1]: (
        "Max. In-Cylinder Press. No.3",
        "Max. In-Cylinder Press. No.1",
        "Max. In-Cylinder Press. No.2",
    ),
    ENGINEERED[2]: ("Indicated Work No.3", "Indicated Work No.1", "Indicated Work No.2"),
    ENGINEERED[3]: ("Effective Work No.3", "Effective Work No.1", "Effective Work No.2"),
}


def engineer_features(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame.copy()
    for name, (c3, c1, c2) in ENGINEERING_INPUTS.items():
        frame[name] = pd.to_numeric(frame[c3], errors="coerce") - (
            pd.to_numeric(frame[c1], errors="coerce") + pd.to_numeric(frame[c2], errors="coerce")
        ) / 2
    return frame


def make_windows(partition: pd.DataFrame, features: list[str]) -> pd.DataFrame:
    records: list[dict] = []
    for scenario, group in partition.groupby(SCENARIO, sort=False):
        group = group.sort_values(ROW).copy()
        row_values = group[ROW].to_numpy(dtype=int)
        segment_ids = np.zeros(len(group), dtype=int)
        if len(group) > 1:
            segment_ids[1:] = np.cumsum(np.diff(row_values) != 1)
        group["_segment_id"] = segment_ids

        for _, segment in group.groupby("_segment_id", sort=False):
            segment = segment.sort_values(ROW)
            values = segment[features].replace([np.inf, -np.inf], np.nan)
            for start in range(0, len(segment) - WINDOW_SIZE + 1, WINDOW_SIZE):
                end = start + WINDOW_SIZE
                labels = segment[TARGET].iloc[start:end]
                if labels.nunique() != 1:
                    raise ValueError(f"Scenario {scenario} has mixed labels in a 20-row window")
                record = values.iloc[start:end].median(axis=0).to_dict()
                record.update(
                    {
                        TARGET: str(labels.iloc[0]),
                        SCENARIO: str(scenario),
                        "Window_Start_Row": int(segment[ROW].iloc[start]),
                        "Window_End_Row": int(segment[ROW].iloc[end - 1]),
                    }
                )
                records.append(record)
    return pd.DataFrame.from_records(records, columns=[*features, TARGET, SCENARIO, "Window_Start_Row", "Window_End_Row"])


def split_scenarios(data: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    train: list[pd.DataFrame] = []
    validation: list[pd.DataFrame] = []
    test: list[pd.DataFrame] = []
    for _, group in data.groupby(SCENARIO, sort=False):
        group = group.sort_values(ROW)
        labels = group[TARGET].dropna().unique()
        if len(labels) != 1:
            raise ValueError(f"Scenario {group[SCENARIO].iloc[0]} contains multiple fault labels")
        count = len(group)
        train_end = int(count * TRAIN_RATIO)
        validation_end = int(count * (TRAIN_RATIO + VALIDATION_RATIO))
        validation_start = min(train_end + PURGE_ROWS, count)
        test_start = min(validation_end + PURGE_ROWS, count)
        train.append(group.iloc[:train_end].copy())
        validation.append(group.iloc[validation_start:validation_end].copy())
        test.append(group.iloc[test_start:].copy())
    return tuple(pd.concat(parts, ignore_index=True) for parts in (train, validation, test))  # type: ignore[return-value]


def weighted_distances(values: np.ndarray, profiles: dict[str, np.ndarray], weights: np.ndarray) -> np.ndarray:
    class_names = list(profiles)
    return np.column_stack(
        [np.sqrt(np.sum(((values - profiles[name]) ** 2) * weights, axis=1) / weights.sum()) for name in class_names]
    )


def partition_metrics(actual: np.ndarray, predicted: np.ndarray) -> dict[str, float | int]:
    return {
        "rows": int(len(actual)),
        "accuracy": round(float(accuracy_score(actual, predicted)), 6),
        "balanced_accuracy": round(float(balanced_accuracy_score(actual, predicted)), 6),
        "macro_f1": round(float(f1_score(actual, predicted, average="macro", zero_division=0)), 6),
    }


def main() -> None:
    if not DATA_PATH.is_file():
        raise FileNotFoundError(DATA_PATH)
    if not MODEL1_PATH.is_file():
        raise FileNotFoundError(f"Model 1 artifact required to derive the web-required sensor list: {MODEL1_PATH}")

    source = pd.read_csv(DATA_PATH, low_memory=False)
    required_metadata = {TARGET, SCENARIO, ROW, LOAD}
    missing = sorted(required_metadata - set(source.columns))
    if missing:
        raise ValueError(f"Source dataset is missing metadata columns: {missing}")

    model1 = joblib.load(MODEL1_PATH)
    model1_features = [str(name) for name in model1["features"]]
    raw_features = [
        name for name in source.select_dtypes(include=[np.number]).columns
        if name not in METADATA
    ]
    engineered = engineer_features(source)
    for name in ENGINEERED:
        if name not in raw_features:
            raw_features.append(name)
    feature_names = raw_features
    if not set(model1_features).issubset(feature_names):
        raise ValueError("Model 1 features do not match the raw sensor columns in the Model 2 dataset")

    for name in feature_names:
        engineered[name] = pd.to_numeric(engineered[name], errors="coerce")
    engineered[LOAD] = pd.to_numeric(engineered[LOAD], errors="coerce")
    engineered[ROW] = pd.to_numeric(engineered[ROW], errors="coerce")
    engineered = engineered.dropna(subset=[TARGET, SCENARIO, ROW, LOAD]).copy()
    engineered[ROW] = engineered[ROW].astype(int)

    models: dict[int, dict] = {}
    for load in LOADS:
        data = engineered.loc[engineered[LOAD] == load].copy()
        if data.empty:
            raise ValueError(f"No source rows found for load {load}")
        train_rows, validation_rows, test_rows = split_scenarios(data)
        train_windows = make_windows(train_rows, feature_names)
        validation_windows = make_windows(validation_rows, feature_names)
        test_windows = make_windows(test_rows, feature_names)
        if min(len(train_windows), len(validation_windows), len(test_windows)) == 0:
            raise ValueError(
                f"Load {load} has an empty training, validation, or test window partition: "
                f"{len(train_windows)}/{len(validation_windows)}/{len(test_windows)}"
            )

        y_train = train_windows[TARGET].astype(str).to_numpy()
        classes = sorted(np.unique(y_train).tolist())
        if len(classes) < 2:
            raise ValueError(f"Load {load} has fewer than two training fault classes")

        imputer = SimpleImputer(strategy="median")
        X_train = imputer.fit_transform(train_windows[feature_names].to_numpy(dtype=float))
        X_validation = imputer.transform(validation_windows[feature_names].to_numpy(dtype=float))
        X_test = imputer.transform(test_windows[feature_names].to_numpy(dtype=float))
        scaler = RobustScaler()
        X_train = scaler.fit_transform(X_train)
        X_validation = scaler.transform(X_validation)
        X_test = scaler.transform(X_test)

        weights = np.asarray([2.0 if name in ENGINEERED else 1.0 for name in feature_names], dtype=float)
        profiles = {
            name: np.median(X_train[y_train == name], axis=0)
            for name in classes
        }
        class_order = list(profiles)

        def predict(values: np.ndarray) -> np.ndarray:
            return np.asarray(class_order, dtype=object)[np.argmin(weighted_distances(values, profiles, weights), axis=1)]

        y_validation = validation_windows[TARGET].astype(str).to_numpy()
        y_test = test_windows[TARGET].astype(str).to_numpy()
        validation_metrics = partition_metrics(y_validation, predict(X_validation))
        test_metrics = partition_metrics(y_test, predict(X_test))
        models[load] = {
            "imputer": imputer,
            "scaler": scaler,
            "reference_profiles": profiles,
            "feature_weights": weights,
            "classes": class_order,
            "train_rows": int(len(train_rows)),
            "train_windows": int(len(train_windows)),
            "validation": validation_metrics,
            "test": test_metrics,
        }
        print(
            f"Load {load}: rows train/validation/test="
            f"{len(train_windows)}/{len(validation_windows)}/{len(test_windows)} windows; "
            f"test accuracy={test_metrics['accuracy']:.4f}, "
            f"balanced accuracy={test_metrics['balanced_accuracy']:.4f}, "
            f"macro F1={test_metrics['macro_f1']:.4f}; classes={class_order}"
        )

    artifact = {
        "version": "modele_2_distance_profiles_v1",
        "source_notebook": "ml/models/fault_classification/modele_2_.ipynb",
        "source_dataset": DATA_PATH.relative_to(REPO_ROOT).as_posix(),
        "source_dataset_rows": int(len(source)),
        "load_bins": list(LOADS),
        "sensor_features": [name for name in raw_features if name not in ENGINEERED],
        "feature_names": feature_names,
        "engineered_features": list(ENGINEERED),
        "model1_required_features": model1_features,
        "window_size": WINDOW_SIZE,
        "purge_rows": PURGE_ROWS,
        "split": {"train": TRAIN_RATIO, "validation": VALIDATION_RATIO, "test": 0.20},
        "distance": "sqrt(sum(weight * squared_scaled_delta) / sum(weight))",
        "classification_mode": "single observation mapped to the nearest 20-row train-window median profile",
        "models": models,
    }

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact, OUTPUT_PATH, compress=3)
    summary_path = OUTPUT_PATH.with_suffix(".summary.json")
    summary_path.write_text(
        json.dumps(
            {
                "version": artifact["version"],
                "source_dataset": artifact["source_dataset"],
                "source_dataset_rows": artifact["source_dataset_rows"],
                "features": len(feature_names),
                "window_size": WINDOW_SIZE,
                "loads": {
                    str(load): {
                        "classes": models[load]["classes"],
                        "train_windows": models[load]["train_windows"],
                        "validation": models[load]["validation"],
                        "test": models[load]["test"],
                    }
                    for load in LOADS
                },
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Wrote {OUTPUT_PATH}")
    print(f"Wrote {summary_path}")


if __name__ == "__main__":
    main()
