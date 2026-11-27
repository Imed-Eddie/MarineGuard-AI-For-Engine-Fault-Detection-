# Machine learning workspace

This directory organizes MarineGuard data exploration and future machine learning workflows. It currently includes the project EDA notebook; model implementations, preprocessing, training, and evaluation implementations are future work.

## Directories

- `datasets/original/`: locally stored source datasets. These files are excluded from Git.
- `datasets/processed/`: cleaned or transformed datasets. These files are excluded from Git by default.
- `notebooks/`: Jupyter notebooks for dataset inspection, EDA, and experiments.
- `models/`: future algorithm implementations, organized into `anomaly_detection/` and `fault_classification/`. Candidate algorithms are not final selections.
- `preprocessing/`: future reusable data validation and transformation code.
- `training/`: future model training scripts.
- `evaluation/`: future metrics and comparative experiments.
- `artifacts/`: locally exported trained models and related outputs; files here are excluded from Git.

When a trained model is eventually exported, save it together with the preprocessing pipeline and feature configuration required to prepare inputs for inference. Document compatible versions and expected input schema.

Place authorized source data in `datasets/original/` locally. Do not commit data files or assume licensing terms; consult the dataset's accompanying documentation.
