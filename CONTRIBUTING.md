# Contributing to MarineGuard

Thanks for helping improve MarineGuard. Keep changes focused, reproducible, and documented.

## Workflow

1. Clone the repository: `git clone <repository-url>` and enter the project directory.
2. Update your local main branch: `git switch main` then `git pull`.
3. Create a feature branch: `git switch -c <type>/<short-description>` (for example, `docs/dataset-notes`).
4. Make a focused change and review `git status` and `git diff` before committing.
5. Commit with a descriptive message using the conventions below.
6. Push your branch and open a pull request against `main`. Summarize the change, rationale, and any relevant data or evaluation details.

## Commit naming

Use a short imperative description with one of these prefixes:

- `feat:` new capability or experiment, e.g. `feat: add anomaly detection experiment`
- `fix:` correction, e.g. `fix: correct preprocessing logic`
- `docs:` documentation, e.g. `docs: update project documentation`
- `refactor:` restructuring without changing behavior, e.g. `refactor: improve data preparation`
- `chore:` maintenance, e.g. `chore: initialize project structure`

## Data, secrets, and generated files

Do not commit source datasets, processed datasets, secrets, virtual environments, caches, or generated model artifacts. The repository ignores the local dataset and artifact directories by default. Keep credentials in local environment files; commit only safe templates such as `.env.example`. Record the source and terms for datasets in project documentation when known; do not assume a dataset license.
