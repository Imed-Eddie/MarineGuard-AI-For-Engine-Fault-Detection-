# MarineGuard web

React, TypeScript, Vite, Tailwind CSS, React Router, Recharts, and Lucide icons. It is the operator dashboard for the MarineGuard backend.

## Pages

| Route | Page |
| --- | --- |
| `/` | Dashboard: totals, recent diagnoses, model status |
| `/diagnoses/new` | New diagnosis: manual form or CSV upload with preview and validation |
| `/diagnoses` | History: search, filters, pagination |
| `/diagnoses/:id` | Results: Stage 1 and Stage 2 outcomes, PDF report link |
| `/models` | Model insights: pipeline status and the model catalog (Model 1 uses all-load detectors in `ml/artifacts/model1/`) |
| `/settings` | API connection, database health, sensor schema |

Stage 1 results of `null` are shown as unavailable, never as Normal or Anomaly.

## Structure

```text
src/
├── api/          # Typed API client, shared types, useAsync hook
├── components/   # AppShell (navigation) and shared UI primitives
├── pages/        # Route components (lazy-loaded)
├── App.tsx       # Router
├── main.tsx      # Entry point
└── index.css     # Tailwind entry and theme
```

## Setup

Requires Node.js `^20.19.0` or `>=22.12.0` (Vite 8 requirement) and npm.

```bash
cd developement/web
npm install
cp .env.example .env     # optional; defaults to http://localhost:8000
```

`VITE_API_URL` points the app at the backend. The default is `http://localhost:8000`.

## Run

Start the backend first (see [../backend/README.md](../backend/README.md)), then:

```bash
npm run dev        # http://localhost:5173
```

## Scripts

| Script | Purpose |
| --- | --- |
| `npm run dev` | Vite dev server (strict port 5173) |
| `npm run typecheck` | TypeScript check without emitting files |
| `npm run build` | Type check and production build to `dist/` |
| `npm run preview` | Serve the production build locally |

`dist/` and `node_modules/` are gitignored.
