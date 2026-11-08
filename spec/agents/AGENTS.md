# Repository Guidelines

> Version 1.1.0 · Updated 2026-11-05

## Project Structure & Module Organization

This is a local workshop-management application split into two services:

- `backend/app/`: FastAPI application. `main.py` owns app setup and routes; domain modules such as `accounts.py`, `workshops.py`, `vehicles.py`, and `client_registration.py` hold feature logic.
- `backend/tests/`: Python `unittest` functional tests. Add new tests using `test_<feature>.py`; the current suite is centralized in `test_module1.py`.
- `frontend/src/`: Vue 3 + TypeScript application. Reusable UI belongs in `components/`; API setup is in `api.ts`; payload factories belong in `factories/`.
- `diagramas/`: Archify JSON specifications, rendered HTML diagrams, and validation receipts. Update these when a documented architecture flow changes.
- `plan.md`: delivery status and planned modules; keep it current after completing a scoped feature.

## Build, Test, and Development Commands

Run backend commands from `backend/`:

```powershell
& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" -m pip install -r requirements.txt
& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" -m unittest discover -s tests -v
& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" -m uvicorn app.main:app --reload --port 8000
```

Run frontend commands from `frontend/`:

```powershell
npm install
npm run build
npm run dev
```

`npm run build` performs TypeScript checking and produces the Vite production bundle. The local UI runs at `http://localhost:5173`.

## Coding Style & Naming Conventions

Use four spaces and `snake_case` in Python; prefer Pydantic models for API input and keep authorization at route boundaries. Use two spaces in Vue/TypeScript, `camelCase` for variables/functions, `PascalCase` for components and classes, and descriptive component names such as `ClientsPanel.vue`.

Preserve existing architectural patterns: frontend payload creation uses Factory Method; backend registration flows use Facade and Observer. Keep validation in both frontend and backend.

## Testing Guidelines

Use `unittest` with names such as `test_vehicle_update_requires_all_main_data_and_staff_role`. Cover authorization, invalid input, duplicates, successful persistence, and audit records for every new write workflow. Run the full backend suite and `npm run build` before handing off changes.

## Commit & Pull Request Guidelines

The existing history uses concise Spanish, module-scoped commits (for example, `Módulo 1: autenticación, roles por sucursal y alta de clientes`). Follow `Módulo N: <scope>` when applicable. Pull requests should summarize behavior changes, list validation commands and results, link the relevant plan item, and include screenshots for visible UI changes. Do not commit `node_modules/`, SQLite databases, or local caches.
