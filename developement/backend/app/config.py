"""Runtime configuration. Secrets are read from the environment (or a local, gitignored .env)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parents[1]

load_dotenv(BACKEND_DIR / ".env")

# Model 1 artifact: all-load anomaly models (40, 60, 75, 85).
# Path is relative to the repository root.
PRODUCTION_ARTIFACT_RELPATH = Path("ml/artifacts/model1/marine_engine_final_models.joblib")

# Model 2 artifact: weighted-distance profiles exported from modele_2_.ipynb.
MODEL2_ARTIFACT_RELPATH = Path("ml/artifacts/model2/modele_2_profile_bundle.joblib")


def _artifact_from_env(variable: str, default_relpath: Path) -> Path:
    raw = os.getenv(variable, "").strip()
    if not raw:
        return REPO_ROOT / default_relpath
    path = Path(raw)
    return path if path.is_absolute() else REPO_ROOT / path


@dataclass(frozen=True)
class Settings:
    database_url: str
    cors_origins: list[str]
    model1_production_artifact: Path
    model2_artifact: Path


def normalize_database_url(url: str) -> str:
    """Accept the plain postgresql:// URL that Neon shows and use the psycopg 3 driver."""
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


def get_settings() -> Settings:
    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        raise RuntimeError(
            "DATABASE_URL is not set. Copy developement/backend/.env.example to .env "
            "and paste your Neon connection string there (never commit it)."
        )
    origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()]
    return Settings(
        database_url=normalize_database_url(database_url),
        cors_origins=origins,
        model1_production_artifact=_artifact_from_env("MODEL1_PRODUCTION_ARTIFACT_PATH", PRODUCTION_ARTIFACT_RELPATH),
        model2_artifact=_artifact_from_env("MODEL2_ARTIFACT_PATH", MODEL2_ARTIFACT_RELPATH),
    )
