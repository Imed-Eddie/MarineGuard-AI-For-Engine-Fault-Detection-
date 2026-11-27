# MarineGuard

MarineGuard is an intelligent marine engine monitoring and fault diagnosis project using machine learning. The project explores methods for identifying abnormal engine behavior and classifying known fault conditions from engine measurements.

> **Status:** Repository initialized. The included notebook contains exploratory data analysis (EDA). Candidate modeling approaches are under consideration; no models are claimed to be trained, deployed, or operational.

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

## Repository structure

```text
.
├── ml/                 # Dataset guidance and future ML workflows
│   ├── datasets/       # Local original and processed data (not committed)
│   ├── notebooks/      # EDA and experiment notebooks
│   ├── preprocessing/  # Future reusable preprocessing code
│   ├── training/       # Future training scripts
│   ├── evaluation/     # Future metrics and comparisons
│   └── artifacts/      # Local model artifacts (not committed)
├── docs/               # Project and architecture documentation
└── .github/            # Contribution templates
```

See [ml/README.md](ml/README.md) for data and artifact guidance.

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
