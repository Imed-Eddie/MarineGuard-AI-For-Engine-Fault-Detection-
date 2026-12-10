"""CSV parsing and validation for uploads.

Two modes share the same 63 sensor columns. Model 1 uses a 59-feature subset; Model 2 uses all 63:

* production (diagnosis upload): sensor columns plus an optional free-text `label`.
  A `load` column, if present, is ignored. Load comes from Engine Speed.

* test (CSV test upload): sensor columns plus required `label` (0 normal, 1 anomalous) and `load`
  (40, 60, 75, or 85). `load` must agree with Engine Speed. These are metadata: they are compared with the
  predictions and are never model inputs.
"""

from __future__ import annotations

import csv
import io
import math
from dataclasses import dataclass, field

from ..features import ENGINE_SPEED, derive_load, feature_names, model1_feature_names
from ..ml.model1 import LOADS

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_ROWS = 500
MAX_TEST_ROWS = 5000
PREVIEW_ROWS = 20
MAX_ERRORS = 200

LABEL_COLUMN = "label"
LOAD_COLUMN = "load"
TEST_COLUMNS = (LABEL_COLUMN, LOAD_COLUMN)


@dataclass
class ParsedRowError:
    row: int
    errors: list[str]
    engine_speed: float | None
    load_bin: int | None


@dataclass
class ParsedRow:
    row: int
    label: str | None
    sensors: dict[str, float]
    load: int | None = None  # test mode only (40, 60, 75, or 85)
    truth: int | None = None  # test mode only (0 normal, 1 anomalous)


@dataclass
class CsvParseResult:
    filename: str
    mode: str = "production"  # production | test
    total_rows: int = 0
    missing_columns: list[str] = field(default_factory=list)
    extra_columns: list[str] = field(default_factory=list)
    valid: list[ParsedRow] = field(default_factory=list)
    invalid: list[ParsedRowError] = field(default_factory=list)
    file_errors: list[str] = field(default_factory=list)

    @property
    def can_import(self) -> bool:
        return not self.file_errors and not self.missing_columns and not self.invalid and bool(self.valid)


def _test_fields(row: dict[str, str], load_bin: int | None, errors: list[str]) -> tuple[int | None, int | None]:
    raw_load = (row.get(LOAD_COLUMN) or "").strip()
    load: int | None = None
    if not raw_load:
        errors.append("load is empty")
    else:
        try:
            value = float(raw_load)
        except ValueError:
            value = math.nan
        if not math.isfinite(value) or not value.is_integer() or int(value) not in LOADS:
            errors.append(f"load must be one of {list(LOADS)} (got '{raw_load}')")
        else:
            load = int(value)
            if load_bin is not None and load != load_bin:
                errors.append(f"load ({load}) does not match Engine Speed (derived load {load_bin}%)")

    raw_label = (row.get(LABEL_COLUMN) or "").strip()
    truth: int | None = None
    if raw_label in ("0", "1"):
        truth = int(raw_label)
    else:
        errors.append(f"label must be 0 (normal) or 1 (anomalous) (got '{raw_label}')")
    return load, truth


def parse_csv(filename: str, content: bytes, *, test: bool = False) -> CsvParseResult:
    """Parse and validate an upload. `test=True` requires the `label` and `load` columns."""
    result = CsvParseResult(filename=filename, mode="test" if test else "production")
    row_limit = MAX_TEST_ROWS if test else MAX_ROWS

    if len(content) > MAX_UPLOAD_BYTES:
        result.file_errors.append(f"File is larger than {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.")
        return result
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        result.file_errors.append("File must be UTF-8 encoded CSV.")
        return result

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        result.file_errors.append("File is empty or has no header row.")
        return result

    headers = [h.strip() for h in reader.fieldnames]
    reader.fieldnames = headers
    sensor_names = list(feature_names())
    required_sensor_names = list(model1_feature_names())
    required_extra = list(TEST_COLUMNS) if test else []
    result.missing_columns = [c for c in required_sensor_names + required_extra if c not in headers]
    # `load` and `label` are never model inputs; in production mode they are accepted but ignored.
    result.extra_columns = [h for h in headers if h not in sensor_names and h not in TEST_COLUMNS]
    if result.missing_columns:
        return result

    has_label = LABEL_COLUMN in headers
    for row_number, row in enumerate(reader, start=2):
        result.total_rows += 1
        if result.total_rows > row_limit:
            result.file_errors.append(f"File has more than {row_limit} data rows; split it into smaller files.")
            break

        errors: list[str] = []
        sensors: dict[str, float] = {}
        for name in required_sensor_names:
            raw = (row.get(name) or "").strip()
            if raw == "":
                errors.append(f"{name} is empty")
                continue
            try:
                value = float(raw)
            except ValueError:
                errors.append(f"{name} is not a number ('{raw}')")
                continue
            if not math.isfinite(value):
                errors.append(f"{name} is not finite")
                continue
            sensors[name] = value

        for name in set(sensor_names) - set(required_sensor_names):
            raw = (row.get(name) or "").strip()
            if not raw:
                continue
            try:
                value = float(raw)
            except ValueError:
                errors.append(f"{name} is not a number ('{raw}')")
                continue
            if not math.isfinite(value):
                errors.append(f"{name} is not finite")
                continue
            sensors[name] = value

        engine_speed = sensors.get(ENGINE_SPEED)
        load_bin = derive_load(engine_speed) if engine_speed is not None else None
        if engine_speed is not None and load_bin is None:
            errors.append("Engine Speed is outside the supported range (0-500 rpm)")

        load = truth = None
        label: str | None = None
        if test:
            load, truth = _test_fields(row, load_bin, errors)
            label = (row.get(LABEL_COLUMN) or "").strip() or None
        elif has_label:
            label = (row.get(LABEL_COLUMN) or "").strip()[:120] or None

        if errors:
            if len(result.invalid) < MAX_ERRORS:
                result.invalid.append(ParsedRowError(row_number, errors, engine_speed, load_bin))
        else:
            result.valid.append(ParsedRow(row_number, label, sensors, load=load, truth=truth))

    if result.total_rows == 0 and not result.file_errors:
        result.file_errors.append("File has a header but no data rows.")
    return result
