# Build brief — make `coding-workshop-participant` behave like the reference app

## Goal
Make this repo's frontend and backend operate exactly like the reference
implementation (the `coding-workshop` repo, which contains a FastAPI backend in
`backend/app/` and a Create-React-App frontend in `unifit/`), **while keeping
this repo's required directory structure and conventions intact**.

This is a *port and adapt*, not a copy. The two repos use different build/deploy
models, so the reference code must be reshaped to fit this repo's conventions.

## Ground rules (do not violate)
- **Preserve the required structure.** Do not delete or move: `backend/_examples/`,
  `backend/README.md`, everything under `bin/`, `docs/`, `infra/`, and the frontend
  skeleton files (`vite.config.js`, `eslint.config.js`, `index.html`, `.env.sample`,
  `package.json`, `README.md`, `public/`).
- **Do not add** `docker-compose.yml` or a `unifit/` folder. Postgres comes from
  this repo's `bin/start-dev.sh`, not Docker Compose.
- The reference repo is read-only reference material. Assume it is extracted at
  `../coding-workshop-reference/` (adjust the path if it's elsewhere). Read from
  it; never modify it.
- Follow this repo's code style: Python = PEP 8, snake_case, type hints, docstrings
  (`.github/instructions/python.instructions.md`); React = camelCase vars,
  PascalCase components, PropTypes, JSDoc (`.github/instructions/react.instructions.md`).
- Work on a branch: `git checkout -b feature/port-reference-app`.

## How the two models differ (read before editing)
- **Backend discovery:** `infra/locals.tf` turns every `backend/<name>/function.py`
  (name not starting with `_` or `.`) into a Lambda: runtime `python3.11`, handler
  `function.handler`, `pip_requirements=true` (installs that folder's
  `requirements.txt`), and a Lambda Function URL. So adding a backend service means
  creating `backend/<name>/function.py` + `requirements.txt` — **no Terraform edits
  needed.**
- **Injected env vars (per Lambda):** `IS_LOCAL`, `POSTGRES_HOST`, `POSTGRES_PORT`,
  `POSTGRES_NAME`, `POSTGRES_USER`, `POSTGRES_PASS`. Locally (LocalStack) these are
  `172.17.0.1 / 5432 / postgres / postgres / postgres123`, `IS_LOCAL=true`. In AWS
  they point at Aurora and `IS_LOCAL=false` (add `sslmode=require`).
- **Dev routing:** `bin/proxy-server.js` (port 3001) reads `frontend/.env.local`
  and routes `GET/POST /api/<name>/<rest>` → `<lambda_function_url>/<rest>`.
  `bin/generate-env.sh` writes `VITE_API_URL` and `VITE_API_ENDPOINTS` (a JSON map
  of `<name>` → Function URL) into `frontend/.env.local`.
- **Frontend:** this repo is **Vite + React 19**, not CRA. Env vars are read via
  `import.meta.env.VITE_*`. Entry is `src/main.jsx`, referenced by root `index.html`.

## Decision: single FastAPI Lambda
Port the reference's whole FastAPI app as ONE Lambda named `api`
(`backend/api/`), wrapped with Mangum. This reproduces the reference behavior with
the least rework. The proxy will expose it under `/api/api/<route>`.

---

## Phase 1 — Backend
1. Create `backend/api/`. Copy the reference `backend/app/` package into
   `backend/api/app/`, and the reference `backend/seed.py` into `backend/api/seed.py`.
2. Create `backend/api/function.py`:
   ```python
   """AWS Lambda entrypoint: serves the FastAPI app via Mangum."""
   from mangum import Mangum
   from app.main import app

   handler = Mangum(app)
   ```
3. Create `backend/api/requirements.txt` = the reference backend requirements **plus**
   `mangum`. Keep: fastapi, sqlalchemy, `psycopg[binary]`, pydantic, pydantic-settings,
   email-validator, bcrypt, pyjwt. (uvicorn optional, only for local running.)
4. Adapt `backend/api/app/config.py` to THIS repo's injected env var names and SSL rule.
   Map fields with explicit aliases and build the URL from them:
   - `POSTGRES_USER` → user, `POSTGRES_PASS` → password, `POSTGRES_NAME` → db,
     `POSTGRES_HOST` → host, `POSTGRES_PORT` → port, `IS_LOCAL` → is_local (bool).
   - `database_url` = `postgresql+psycopg://{user}:{pass}@{host}:{port}/{db}`, and when
     `is_local` is false, append `?sslmode=require`.
   - Defaults should match local LocalStack values (`postgres/postgres/postgres123`,
     host `localhost`, port `5432`) so `seed.py` works from the host.
   - Keep `secret_key` (JWT) with a dev default; note it should be overridden in prod.
5. In the routers, ensure routes are served WITHOUT an `/api` prefix
   (`/auth/login`, `/employees`, …). If the reference prefixes routers with `/api`,
   strip that prefix. (The proxy already supplies the `/api/<name>` segment.)
   Update the health route accordingly (e.g. `/health`).
6. Leave `backend/_examples/` and `backend/README.md` exactly as they are.

### Phase 1 verification
- `cd backend/api && python -m venv .venv && . .venv/bin/activate` (Windows:
  `.venv\Scripts\activate`) `&& pip install -r requirements.txt`.
- `python -c "import function; print(function.handler)"` imports cleanly.
- Optionally run locally: `uvicorn app.main:app --port 8000` and hit `/health`.

---

## Phase 2 — Frontend
1. Replace the contents of `frontend/src/` with the reference `unifit/src/`
   (pages, components, `api.js`, `auth.js`, `hooks.js`, `metrics.js`, `responsive.js`,
   `theme.js`, `App.js`). Do **not** bring over CRA-only files: `reportWebVitals.js`,
   `setupTests.js`, `*.test.js`, `logo.svg`.
2. Convert CRA → Vite:
   - Rename every `src/**/*.js` that contains JSX to `.jsx` (Vite's React plugin only
     transforms `.jsx`). Imports without extensions keep working.
   - Replace `unifit/src/index.js` with `frontend/src/main.jsx` that mounts `App`
     inside `<ThemeProvider theme={theme}><CssBaseline/>…`, matching the reference
     entry (drop the `reportWebVitals()` call).
   - Ensure root `index.html` has `<div id="root">` and
     `<script type="module" src="/src/main.jsx">` (Vite default — keep this repo's
     `index.html`).
3. API base + env:
   - In `api.js`, replace the base-URL line with:
     ```js
     const BASE = `${import.meta.env.VITE_API_URL || "http://localhost:3001"}/api/api`;
     ```
     (`/api` = proxy convention, second `api` = the Lambda's name from Phase 1.)
   - Remove the leading `/api` from every request path in `api.js` so they read
     `/auth/login`, `/employees`, etc. (BASE now supplies the `/api/api` segment).
   - Replace any other `process.env.REACT_APP_*` with `import.meta.env.VITE_*`.
4. Dependencies — add to `frontend/package.json` (keep this repo's Vite scripts and
   React 19): `@mui/material@^6`, `@mui/icons-material@^6`, `@emotion/react`,
   `@emotion/styled`, `react-router-dom@^6`, `react-responsive@^10`. Do NOT add
   `react-scripts`, and remove any CRA `"proxy"` field or `eslintConfig` block.
5. Update `frontend/.env.sample` to include Vite vars so `npm run dev` works before
   `generate-env.sh` runs:
   ```
   VITE_API_URL=http://localhost:3001
   VITE_API_ENDPOINTS='{}'
   REACT_APP_API_URL=http://localhost:3001
   REACT_APP_API_ENDPOINTS='{}'
   ```
6. Keep `eslint.config.js`, `vite.config.js`, and `index.html`. Make sure the app
   still lints (`npm run lint`); add PropTypes/JSDoc where the linter requires.

### Phase 2 verification
- `cd frontend && npm install && npm run dev` → app loads at `http://localhost:3000`
  and shows the login page (real sign-in needs the backend running).

---

## Phase 3 — Wire up and verify end to end (local)
1. From repo root, start the full local stack: `./bin/start-dev.sh`
   (brings up Postgres, LocalStack, deploys the `api` Lambda, runs `generate-env.sh`,
   the proxy on 3001, and the frontend on 3000).
2. Seed the database (from the host, where Postgres is on `localhost:5432`):
   ```
   cd backend/api && . .venv/bin/activate
   IS_LOCAL=true POSTGRES_HOST=localhost POSTGRES_PORT=5432 \
   POSTGRES_NAME=postgres POSTGRES_USER=postgres POSTGRES_PASS=postgres123 \
   python seed.py
   ```
3. Open `http://localhost:3000`, sign in with a reference demo account
   (e.g. `hr@acmecorp.com` / `password123`), and confirm the role-based dashboards,
   CRUD, and reports work like the reference.

---

## Phase 4 — Cleanup
- Confirm the required structure is intact (diff the tree against the spec).
- Remove any stray CRA artifacts and the temporary reference folder if you copied it
  inside the repo.
- `git add -A && git commit -m "Port reference app into participant structure"`.

## Definition of done
- `backend/_examples/`, `bin/`, `docs/`, `infra/`, and the frontend skeleton files are
  unchanged in place.
- `backend/api/function.py` exists and imports; Terraform discovers one `api` Lambda.
- `npm run dev` shows the login page; full `start-dev.sh` + seed yields a working,
  role-aware app identical in behavior to the reference.
