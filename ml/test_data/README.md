# Model 1 test CSV

`model1_test.csv` is a stratified sample of real rows from the processed Model 1 dataset
(`ml/datasets/processed/dataset_model1_detection_40_75.csv`, built from `Marine_Engine_Fault_Data`). It is used
only to test CSV upload and inference of the Model 1 production bundle (`ml/artifacts/model1/`) on the website.

## Columns

- 63 sensor columns: the Model 1 feature list, in the artifact's order (`app/data/feature_schema.json`).
- `load`: operating load, 40 or 75. Must match the row's Engine Speed (40 for up to 330 rpm, 75 for above 365 up to
  388 rpm). The app checks this.
- `label`: ground truth from the dataset's `Anomaly State` (0 = Normal, 1 = Abnormal).

`load` and `label` are never model inputs. The production model receives only the 63 sensor columns.

## How the rows were made

- Source: `ml/datasets/processed/dataset_model1_detection_40_75.csv` (loads 40 and 75 only).
- Sampling: 500 rows for each (load, label) pair, `random_state=42`, kept in original row order.
- Result: 2,000 rows (40 normal 500, 40 abnormal 500, 75 normal 500, 75 abnormal 500).

| Load | Label 0 (Normal) | Label 1 (Abnormal) |
|---|---:|---:|
| 40 | 500 | 500 |
| 75 | 500 | 500 |

## Caveat: illustrative, in-sample metrics

The Model 1 models were fitted on normal observations from this same dataset (80% of normal rows per load).
Rows in this file may therefore have been seen during training, and the metrics from this file are
**illustrative and in-sample**. They are not an independent evaluation. They are not the notebook's full-fold
metrics, and this sample does not reproduce them.

## Results on this file (current bundle, in-sample)

Computed offline with the same bundle the website uses. The Model Test page recomputes them from the uploaded file.

| Measure | Value |
|---|---:|
| TP / TN / FP / FN | 522 / 663 / 337 / 478 |
| Accuracy | 59.3% |
| Precision | 60.8% |
| Recall | 52.2% |
| Specificity | 66.3% |
| F1 | 56.2% |

Load 40 accuracy is 61.1%; load 75 accuracy is 57.4%.

## Known limitation: detection depends on fault type

Model 1 is **not a general fault detector**. It was fitted on normal rows only, so it flags whatever deviates
from normal, and some faults barely move the 63 sensors. In-sample rates over the full processed dataset, at the
production thresholds (load 40: 16.732600; load 75: 14.333700):

| Fault | Load | Rows | Abnormal rows flagged | ROC AUC (fault vs normal, same load) |
|---|---:|---:|---:|---:|
| Clogged injector nozzles | 40 | 3,377 | 100.0% | 0.997 |
| Clogged injector nozzles | 75 | 1,918 | 100.0% | 0.933 |
| AC fouling | 40 | 4,678 | 65.5% | 0.755 |
| AC fouling | 75 | 6,354 | 63.2% | 0.698 |
| AF clogging | 40 | 4,820 | 11.8% | 0.502 |
| AF clogging | 75 | 5,918 | 3.6% | 0.188 |
| Turbine degradation | 40 | 6,397 | 3.7% | 0.410 |

Turbine degradation scores as more normal than normal rows at load 40 (ROC AUC 0.41), and AF clogging at load 75
scores as more normal than normal rows (ROC AUC 0.19), so changing the threshold alone cannot detect them.

**Normal rows are also flagged.** Across the processed dataset, 29.5% of load-40 normal rows (15,131 rows) and
35.1% of load-75 normal rows (9,867 rows) are flagged. The threshold is the 15th percentile of the calibration
rows, which are the last 20% of each scenario's normal rows in run order; those calibration rows are flagged at
15%, by design. The fitted rows, which the model was trained on, are flagged at about 40%. The cause was not
investigated. The practical effect is that the threshold does not carry over to the training normals, and the
false-alarm rate on normal rows is higher than the 15% calibration target suggests.
These are in-sample rates, not an independent test. Improving the fault types above would need new training,
which is not part of the current app.

## Direct test file: `direct_test_upload.csv` and `direct_test_expected.csv`

A smaller 60-row file for checking the whole website path, with expected results written down before upload.

- **Rows.** 63 sensor columns, `label`, `load`. Each row is sampled from per-class statistics in PCA space,
  fitted to the processed Model 1 dataset (seed 20260513), clipped to each class's observed range, with `load`
  matching the row's Engine Speed. No row is an exact copy of a dataset row. Generated rows are not near-duplicates
  of dataset rows (median nearest-neighbour distance 2.60, against 0.50 for dataset rows to each other).
- **Mix.** 25 rows with `label` 0 (10 at load 40, 15 at load 75) and 35 with `label` 1 (20 at load 40, 15 at load 75).
- **Answer key** (`direct_test_expected.csv`, one row per upload row). It gives the true fault type of each row, the
  app's expected Stage 1 and Stage 2 outputs, and whether each one is correct. The expected outputs come from running the app's own
  code (`run_diagnosis` and `run_csv_test`), cross-checked against the live `POST /api/evaluations/model1/csv`
  response, which matched exactly. That run was saved as evaluation id 7.

| Result | Value |
|---|---:|
| Stage 1 NORMAL / ABNORMAL | 36 / 24 |
| Stage 2 on ABNORMAL: AC fouling / injector nozzle / no specific fault type | 5 / 2 / 17 |
| TP / TN / FP / FN | 16 / 17 / 8 / 19 |
| Accuracy / precision / recall / specificity / F1 | 55.0% / 66.7% / 45.7% / 68.0% / 54.2% |

These are the app's current outputs on synthetic-style rows, not a benchmark of the model. Rows were sampled from
distributions fitted to the training data, so the metrics are illustrative and not an independent test. The
`true_fault_type` column is the fault class each row was sampled from (`Normal`, `AC_Fouling`, `AF_Clogging`,
`Injector_Nozzle`, `Turbine_Degradation`). The app never sees it.

`direct_test_expected.csv` columns: `csv_row`, `load`, `label`, `true_fault_type`, `stage1`, `stage1_result`,
`stage2_fault_type`, `fault_type_result`, `overall_status`. `stage1_result` is `correct` when the app's NORMAL/ABNORMAL
matches `label`. For abnormal rows, `fault_type_result` is `correct`, `wrong`, `unnamed` ("No specific fault type
identified"), `missed` (Stage 1 said NORMAL), or `no turbine class in Model 2`. The upload file itself has no
fault-type column, so compare its results against the answer key.

Results for the abnormal rows (35): AC fouling 5 correct, 1 unnamed, 4 missed; AF clogging 10 missed; injector
nozzle 2 correct, 8 unnamed; turbine degradation 5 missed (no turbine class in Model 2).

## Using it

1. Run the backend with the Model 1 production bundle (see `developement/backend/README.md`).
2. Open **Model Test** on the website and upload this file (at most 5,000 rows allowed).
3. The page shows predictions and confusion metrics computed live from the model output, labelled illustrative.

Ordinary analysis on **New Diagnosis** accepts at most 500 data rows and ignores `load` and `label`. To test that
path, use the header plus the first 500 data rows of this file.
