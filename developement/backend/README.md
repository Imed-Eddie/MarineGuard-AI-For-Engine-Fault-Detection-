# MarineGuard backend

FastAPI serves the React app, validates sensor payloads, runs the two model stages, and stores diagnosis history and Model 1 evaluation runs.

## Run locally

From this directory, activate the project virtual environment and run:

```powershell
$env:PYTHONPATH = "."
.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000
```

The app uses `DATABASE_URL` from `.env` when set. Otherwise it uses the configured local SQLite database. Set `MODEL1_PRODUCTION_ARTIFACT_PATH` or `MODEL2_ARTIFACT_PATH` only when the default repository artifacts are elsewhere.

## Inputs and diagnosis flow

`GET /api/features` lists 63 numeric sensor columns and identifies the 59 fields required by Model 1. The remaining four fields are optional: `Exh.Gas Vol. Flow (From Engine Speed)`, `LO Cooling Water Temp. Out`, `Total Input Energy`, and `Water Brake Weight`. Unknown keys are rejected. Model 1 receives only its 59 artifact features. Model 2 can use the optional values; when omitted, its saved training imputer fills them.

Manual diagnoses and production CSV imports require the 59 Model 1 inputs. The supported loads are 40, 60, 75, and 85, selected from Engine Speed. Stage 2 runs only when Model 1 returns ABNORMAL. Model results are estimates for maintenance decision support, not confirmed diagnoses.

## Model 1 artifact

The backend loads `ml/artifacts/model1/marine_engine_final_models.joblib`; it does not train the model. The bundle contains a detector for each supported load and uses 59 features. A Model 1 output summary beside the bundle records observed predictions over 114,770 rows of the source dataset. Those counts describe model output and are not an independent validation result.

## Model 2 artifact

Source notebook: `ml/models/fault_classification/modele_2_.ipynb`.

The exported bundle is `ml/artifacts/model2/modele_2_profile_bundle.joblib`. Regenerate it from the repository root with:

```powershell
python ml/training/export_model2_profile_bundle.py
```

The exporter follows the notebook’s per-load chronology: median aggregation into non-overlapping 20-reading windows, scenario boundary purging, train-only median imputation and robust scaling, four engineered imbalance features, and weighted Euclidean distance to load-specific class profiles. Model 2 supports all four loads. Available classes are:

| Load | Classes |
| --- | --- |
| 40 | AC Fouling, AF Clogging, Injector Nozzle, Turbine Degradation |
| 60 | AC Fouling, AF Clogging, Injector Nozzle, Pump Cavitation, Turbine Degradation |
| 75 | AC Fouling, AF Clogging, Injector Nozzle |
| 85 | AC Fouling, AF Clogging, Injector Nozzle, Pump Cavitation, Turbine Degradation |

Window test balanced accuracy from the chronological within-scenario splits is 0.8333, 0.9920, 1.0000, and 1.0000 for loads 40, 60, 75, and 85, respectively. These are not independent scenario holdouts. The web form supplies one reading, so runtime classification is an experimental single-reading nearest-profile estimate and is not validated by those window metrics.

## API

The API is served under `/api`. `/api/models/status` reports artifact availability and output summaries, `/api/features` returns feature metadata, and `/api/diagnoses` accepts manual inputs and lists stored diagnosis history. `/api/evaluations/model1/csv` evaluates labelled CSV rows with Model 1 and stores evaluation summaries. Evaluation CSVs require the 59 Model 1 sensor fields, `load`, and `label`; optional sensor columns are accepted.

The database tables owned by this app are `diagnoses` and `model1_evaluations`.
