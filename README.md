# FridgeChef

ADA University, CSCI 3509 Intro to Software Engineering, Fall 2026, Group 17

FridgeChef helps users use what is already in their fridge: keep track of pantry ingredients, get AI recipe suggestions, plan the week's dinners and get a shopping list of missing ingredients.

This repository started as the **Assignment 2 API prototype** (ingredient CRUD with mock data and fixed tokens). The term project keeps the same `/api/v1` paths, ingredient fields, JSON response format, validation and access rules, and adds:

| Added | How |
| --- | --- |
| Real database | SQLite file through SQLAlchemy, with keys and constraints (no setup needed) |
| Real login | Register / log in, bcrypt password hashes, JWT tokens, user and admin roles checked on the server |
| Frontend | React + Tailwind CSS (Vite) |
| AI features | Google Gemini Flash suggests recipes from the pantry and reads ingredients from a photo; called only from the backend, with output checks and a fallback |
| Meal plan + shopping list | Weekly plan, list of missing ingredients |
| Monitoring + alerting | 7 metrics with thresholds; alerts appear live on the Admin page (red banner) and in the server log |
| Automated tests | 13 pytest tests |

**For detailed instructions on running: [HOW_TO_RUN.md](HOW_TO_RUN.md).**

Docs: [API documentation](API_DOCS.md) · [use cases](docs/USE_CASES.md) · [alert runbook](docs/RUNBOOK.md) · [AI evaluation](backend/eval/) · [contributors](CONTRIBUTORS.md)

## Project structure

```
backend/        FastAPI API (app/), tests/, eval/ (AI evaluation)
frontend/       React + Tailwind app
docs/           use cases, runbook, diagrams
API_DOCS.md     endpoint reference (continues the Assignment 2 docs)
requests.http   example requests (VS Code REST Client)
```

## Setup from scratch

You need: Python 3.10+ and Node 20+. No database setup: the database is a file (`backend/fridgechef.db`) created on first start.

### 1. Backend
```bash
cd backend
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
cp .env.example .env           # Windows: copy .env.example .env
```
Fill in `backend/.env`:
- `GEMINI_API_KEY`: free key from https://aistudio.google.com/apikey
- `JWT_SECRET`: any long random string

To start over with an empty database, stop the backend and delete `backend/fridgechef.db`.

Run:
```bash
python -m uvicorn app.main:app --reload --port 8000
```
Tables are created and demo recipes and an admin account are added on first start.
Open `http://127.0.0.1:8000/api/v1/greeting` to see the project page (as in Assignment 2), or `http://127.0.0.1:8000/docs` for interactive API docs.

Admin login: `admin@fridgechef.app` / `Admin12345` (change it in `.env`).

### 2. Frontend
```bash
cd frontend
npm install
npm run dev                    # http://localhost:5173 (forwards /api to port 8000)
```

## Tests
```bash
cd backend
python -m pytest -q            # 13 tests: auth, validation, 403 rule, roles, AI checks + fallback, photo scan, meal plan, alerts
```

## AI evaluation
```bash
cd backend
python -m eval.run_eval        # runs 20 test pantries against Gemini, writes eval/results.md
```

## Live alert demo
1. Log in as admin, open **Admin**, click **Simulate AI outage**.
2. In another browser window, log in as a user, open **Recipes**, click **Suggest recipes** 3 times.
   The app still answers using the fallback recipe book.
3. Within 15 seconds (or click **Check alerts now**) a red alert banner appears in the admin's window, and the server log shows:
   ```
   [ALERT] AI fallback rate (AI)
   Value: 100% | Threshold: > 30% | Window: 10 min
   ```
4. Click **Stop AI outage**. Response steps are in [docs/RUNBOOK.md](docs/RUNBOOK.md).

## Endpoints

| Method | Path | Who |
| --- | --- | --- |
| POST | `/api/v1/auth/register`, `/api/v1/auth/login` | anyone |
| GET, POST | `/api/v1/ingredients` | user (admin sees all) |
| GET, PUT, DELETE | `/api/v1/ingredients/{id}` | owner or admin |
| POST | `/api/v1/ingredients/scan` | user |
| POST | `/api/v1/recipes/suggestions` | user |
| GET, POST | `/api/v1/meal-plan` | user |
| DELETE | `/api/v1/meal-plan/{id}` | user |
| GET | `/api/v1/shopping-list` | user |
| GET | `/api/v1/admin/users`, PATCH `/api/v1/admin/users/{id}` | admin |
| GET | `/api/v1/admin/metrics` | admin |
| POST | `/api/v1/admin/ai-outage`, `/api/v1/admin/alerts/check` | admin |
| GET | `/api/v1/greeting`, `/health` | anyone |

Full details: [API_DOCS.md](API_DOCS.md).

## Team

| Member | Student ID |
|---|---|
| Ismayil Aliyev | ialiyev23021 |
| Kamal Hasanov | khasanov15271 |
| Ahmad Taghiyev | ataghiyev15190 |
