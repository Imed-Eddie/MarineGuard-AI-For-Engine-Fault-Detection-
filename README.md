# MarineGuard

MarineGuard is an intelligent marine engine monitoring and fault diagnosis project using machine learning. The project explores methods for identifying abnormal engine behavior and classifying known fault conditions from engine measurements.

> **Status:** A web application for diagnosis workflows is in place under `developement/`, with a FastAPI backend and a React frontend. Model 1's four-load artifact and Model 2's classifier artifact are included locally. This is a prototype; no model is claimed to be deployed.

## Objectives

- Explore marine engine measurements and assess dataset quality.
- Investigate anomaly detection for distinguishing normal from anomalous behavior.
- Investigate classification of anomalous measurements into known fault categories.
- Compare candidate methods through documented, reproducible experiments.

## Machine learning tasks

### 1. Anomaly detection

Identify normal and anomalous engine behavior. Candidate approaches include Isolation Forest, One-Class SVM, and an autoencoder. These are experimental candidates, not selected models.

### 2. Fault classification

Classify anomalous measurements into five categories: AC Fouling, AF Clogging, Injector Nozzle, Pump Cavitation, and Turbine Degradation. Candidate approaches include self-training with Random Forest, self-training with SVM, and a Random Forest baseline. These methods have not been finalized.

## Technology stack

Planned tools include Python, Jupyter Notebook, NumPy, Pandas, Scikit-learn, Matplotlib, and Seaborn. PyTorch may be used if an autoencoder experiment requires it.

## Application

The `developement/` folder contains the diagnosis application:

- **Backend** (`developement/backend/`): Python, FastAPI, Pydantic, SQLAlchemy, and PostgreSQL (Neon). It provides the diagnosis, history, dashboard, model-status, and PDF report endpoints.
- **Web** (`developement/web/`): React, TypeScript, Vite, Tailwind CSS, React Router, Recharts, and Lucide. Pages: Dashboard, New Diagnosis (manual form and CSV upload with validation), Diagnosis Results, Diagnosis History, Model Insights, and Settings.
- **Mobile** (`developement/mobile/`): placeholder only.

### Diagnosis workflow

1. **Stage 1, anomaly detection.** Adapter in `backend/app/ml/model1.py`. Returns normal, anomaly, or no result. A missing model yields no result, which is never shown as Normal or Anomaly.
2. **Stage 2, fault classification.** Adapter in `backend/app/ml/model2.py`. Runs only on rows Stage 1 reports as ABNORMAL, using the weighted-distance profile bundle exported from `modele_2_.ipynb`. It covers all four load bins and returns the closest available load-specific fault profile. The web app has one sensor reading, while the notebook trains on 20-reading windows; this single-reading estimate is experimental.

### Neon PostgreSQL setup

1. Create a project at [neon.tech](https://neon.tech).
2. Copy the connection string from the Neon dashboard (**Connect**).
3. Copy `developement/backend/.env.example` to `developement/backend/.env` and set `DATABASE_URL`. The `.env` file is gitignored. Never commit a real connection string.

### Run locally

Backend (port 8000):

```bash
cd developement/backend
python -m venv .venv && .venv\Scripts\activate
pip install fastapi uvicorn "sqlalchemy>=2" "psycopg[binary]" reportlab pandas numpy scikit-learn joblib python-multipart python-dotenv
uvicorn app.main:create_app --factory --reload --port 8000
```

Web (port 5173):

```bash
cd developement/web
npm install
npm run dev
```

Open http://localhost:5173. API docs are at http://localhost:8000/docs. Test suites: `python -m pytest -q` in the backend and `npm run build` in the web app. See the README in each folder for details.

## Repository structure

```text
.
├── developement/       # Application code
│   ├── backend/        # FastAPI service (see backend/README.md)
│   ├── web/            # React web app (see web/README.md)
│   └── mobile/         # Placeholder
├── ml/                 # Dataset guidance and ML workflows
│   ├── datasets/       # Local original and processed data (not committed)
│   ├── notebooks/      # EDA and experiment notebooks
│   ├── models/         # Model-specific folders (READMEs only, no trained models)
│   ├── preprocessing/  # Future reusable preprocessing code
│   ├── training/       # Future training scripts
│   ├── evaluation/     # Future metrics and comparisons
│   └── artifacts/      # Local model artifacts (not committed)
├── docs/               # Project and architecture documentation
└── .github/            # Contribution templates
```

See [ml/README.md](ml/README.md) for data and artifact guidance.

## Model integration status

- **Model 1 (anomaly detection).** `ml/artifacts/model1/marine_engine_final_models.joblib` contains detectors for loads 40, 60, 75, and 85. The app selects a detector from Engine Speed and shows NORMAL or ABNORMAL. Model 1 uses 59 sensor features; the form accepts the shared 63 sensor inputs also used by Model 2. The app does not train models. If the artifact is missing, Stage 1 shows as unavailable.
- **Limitation.** Model 1 results are not validated for real-world engine diagnosis. See `developement/backend/README.md` for artifact details and Model 2 load limitations.
- **CSV test.** `ml/test_data/model1_test.csv` holds 2,000 labelled rows from the original dataset. Uploading it on the Model Test page runs the Model 1 bundle and reports in-sample, illustrative results only (see `ml/test_data/README.md`).
- **Feature schema.** The form requires the 59 Model 1 sensor inputs. Four other sensor inputs are optional; Model 2 imputes missing optional values using its training medians.
- **Model 2 (fault classification).** The app uses `ml/artifacts/model2/modele_2_profile_bundle.joblib`, exported from `ml/models/fault_classification/modele_2_.ipynb`. It has load-specific profiles for 40, 60, 75, and 85. Its chronological within-scenario window metrics do not validate the single-reading web adaptation. Details are in `developement/backend/README.md`.
- **Remaining work.** Validate Model 2 using independent scenario holdouts and validate the single-reading web adaptation with real diagnoses.

## Architecture

_Project architecture diagram placeholder: add a diagram here as the workflow is defined._

## Development roadmap

1. Organize and document the dataset and existing EDA.
2. Define data validation and preprocessing conventions.
3. Establish evaluation protocols and baselines for anomaly detection.
4. Compare candidate fault-classification approaches.
5. Document experimental results and model packaging requirements.

The roadmap describes planned work; it does not imply implementation is complete.

## Team collaboration

Use feature branches and pull requests for changes. Keep experiments reproducible, describe data and evaluation choices, and do not commit datasets, secrets, virtual environments, or generated model files. See [CONTRIBUTING.md](CONTRIBUTING.md).
