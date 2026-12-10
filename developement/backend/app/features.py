"""Sensor feature schema shared by the API, CSV validation, and the ML adapters.

The list is generated from the dataset's own metadata (see app/data/feature_schema.json),
not typed by hand.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

SCHEMA_PATH = Path(__file__).resolve().parent / "data" / "feature_schema.json"
ENGINE_SPEED = "Engine Speed"

# Engine Speed (rpm) -> operating load bin, identical to the bins used in the Model 1 notebook.
# Each interval is (lower_exclusive, upper_inclusive].
LOAD_BINS: tuple[tuple[float, float, int], ...] = (
    (0.0, 330.0, 40),
    (330.0, 365.0, 60),
    (365.0, 388.0, 75),
    (388.0, 500.0, 85),
)


@lru_cache(maxsize=1)
def feature_schema() -> dict:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def feature_names() -> tuple[str, ...]:
    return tuple(f["name"] for f in feature_schema()["features"])


@lru_cache(maxsize=1)
def model1_feature_names() -> tuple[str, ...]:
    return tuple(f["name"] for f in feature_schema()["features"] if f.get("required_for_model1", True))


def derive_load(engine_speed: float) -> int | None:
    for lower, upper, load in LOAD_BINS:
        if lower < engine_speed <= upper:
            return load
    return None
