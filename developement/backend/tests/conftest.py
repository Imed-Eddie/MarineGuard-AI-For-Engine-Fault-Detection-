from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.features import feature_names
from app.main import create_app


@pytest.fixture()
def sensors() -> dict[str, float]:
    """A plausible sensor record at 75% load (Engine Speed 375 rpm). Values are arbitrary test inputs."""
    values = {name: 1.0 for name in feature_names()}
    values["Engine Speed"] = 375.0
    return values


@pytest.fixture(scope="session")
def fitted_ocsvm():
    """A small One-Class SVM fitted on random data. Test scaffolding only, never shipped."""
    pd = pytest.importorskip("pandas")
    np = pytest.importorskip("numpy")
    from sklearn.svm import OneClassSVM

    names = list(feature_names())
    rng = np.random.default_rng(0)
    X = pd.DataFrame(rng.normal(size=(200, len(names))), columns=names)
    return OneClassSVM(nu=0.1, gamma="scale").fit(X)


@pytest.fixture()
def model1_artifact(tmp_path, fitted_ocsvm):
    """Write a production-shaped bundle with one model per load (layout written by ml/training/export_model1_bundle.py)."""
    joblib = pytest.importorskip("joblib")
    path = tmp_path / "production_bundle.joblib"
    joblib.dump(
        {
            "version": "test",
            "feature_names": list(feature_names()),
            "loads": [40, 75],
            "models": {
                40: {"model": fitted_ocsvm, "threshold": 0.0},
                75: {"model": fitted_ocsvm, "threshold": 0.0},
            },
        },
        path,
    )
    return path


def build_model2_bundle() -> dict:
    """Fit a small kNN Label Spreading model with the notebook's structure. Synthetic data, test scaffolding only."""
    pd = pytest.importorskip("pandas")
    np = pytest.importorskip("numpy")
    from sklearn.preprocessing import StandardScaler
    from sklearn.semi_supervised import LabelSpreading

    names = list(feature_names())
    rng = np.random.default_rng(1)
    centres = rng.normal(scale=3.0, size=(3, len(names)))
    raw = np.vstack([centres[c] + rng.normal(size=(100, len(names))) for c in range(3)])
    raw[:, names.index("Engine Speed")] = 375.0  # constant, so the load-75 test rows stay in range
    y = np.repeat(np.arange(3), 100)
    y_semi = y.copy()
    y_semi[::2] = -1  # hide half of the labels, as the notebook does
    scaler = StandardScaler().fit(pd.DataFrame(raw, columns=names))
    X = scaler.transform(pd.DataFrame(raw, columns=names))
    model = LabelSpreading(kernel="knn", n_neighbors=5, alpha=0.1, max_iter=30, tol=0.001).fit(X, y_semi)
    return {
        "model": model,
        "scalers": {40: scaler, 75: scaler},
        "X_train_scaled": X,
        "y_train_semi": y_semi,
        "feature_columns": list(names),
        "classes": ["AC_Fouling", "AF_Clogging", "Injector_Nozzle"],
        "loads": [40, 75],
    }


@pytest.fixture()
def model2_bundle() -> dict:
    return build_model2_bundle()


@pytest.fixture()
def model2_artifact(tmp_path, model2_bundle):
    joblib = pytest.importorskip("joblib")
    path = tmp_path / "label_spreading_model.joblib"
    joblib.dump(model2_bundle, path)
    return path


@pytest.fixture()
def client(tmp_path):
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        cors_origins=["http://localhost:5173"],
        model1_production_artifact=tmp_path / "missing_production.joblib",
        model2_artifact=tmp_path / "missing_model2.joblib",
    )
    app = create_app(settings)
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def model1_client(tmp_path, model1_artifact):
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'test_model1.db'}",
        cors_origins=["http://localhost:5173"],
        model1_production_artifact=model1_artifact,
        model2_artifact=tmp_path / "missing_model2.joblib",
    )
    app = create_app(settings)
    with TestClient(app) as c:
        yield c
