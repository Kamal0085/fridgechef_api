# How to run FridgeChef (team guide)

Follow this once to set up, then use **"Every time"** to start the app.
Commands are shown for **Mac**; Windows differences are in brackets.

---

## 1. Install the tools (once)

You need **Python 3.10+** and **Node.js 20+**. Check in Terminal (Windows: PowerShell):

```
python3 --version        (Windows: python --version)
node --version
```

If one is missing:
- **Python:** download from https://www.python.org/downloads/
- **Node.js:** download the **LTS** installer from https://nodejs.org
  (or, if you have conda: `conda install -c conda-forge nodejs -y`)

Close and reopen Terminal after installing anything.

---

## 2. Get the code (once)

```
git clone https://github.com/Kamal0085/fridgechef_api.git
cd fridgechef_api
```

---

## 3. Set up the backend (once)

```
cd backend
python3 -m venv .venv                  (Windows: python -m venv .venv)
source .venv/bin/activate              (Windows: .venv\Scripts\activate)
python -m pip install -r requirements.txt
cp .env.example .env                   (Windows: copy .env.example .env)
```

### Add a Gemini API key

1. Go to https://aistudio.google.com/apikey and click **Create API key** (free).
2. Open the settings file:
   ```
   open -e .env                        (Windows: notepad .env)
   ```
3. Paste your key after `GEMINI_API_KEY=` (no spaces, no quotes) and check this line:
   ```
   GEMINI_API_KEY=AIza...your-key...
   GEMINI_MODEL=gemini-3.5-flash-lite
   ```
4. Save and close.

**Never** put the key in chat, slides or GitHub. `.env` is already git-ignored.

---

## 4. Set up the frontend (once)

Open a **second** Terminal tab (Cmd + T):

```
cd fridgechef_api/frontend
npm install
```

---

## Every time: start the app

You need **two Terminal tabs running at the same time**. Do not close them during the demo.

**Tab 1, backend**
```
cd fridgechef_api/backend
source .venv/bin/activate              (Windows: .venv\Scripts\activate)
python -m uvicorn app.main:app --port 8000
```
Ready when you see `Application startup complete`.

**Tab 2, frontend**
```
cd fridgechef_api/frontend
npm run dev
```
Ready when you see `Local: http://localhost:5173/`.

**Browser**
- **Window A (user):** normal Chrome window, open http://localhost:5173
- **Window B (admin):** incognito window (Cmd + Shift + N), open http://localhost:5173,
  log in with `admin@fridgechef.app` / `Admin12345`, click **📊 Admin**

The database is a file (`backend/fridgechef.db`) created on first start. A new database has
**only the admin account**, so a normal user must **Sign up** first.

---

## Demo script (~3 min)

**User (Window A)**
1. Click **No account? Sign up**, use `kamal@test.com` / `password123`.
2. **🧺 Pantry:** add **Eggs, Tomatoes, Onion, Cheese**.
3. Error path: add **Milk** with quantity **-1**. A red error appears (server validation).
4. **✨ Recipes**, then **Suggest recipes**. Cards show a purple **✨ AI** tag, ✓ have / ✗ missing.
5. Pick **Mon**, then **Add to meal plan**. Open **📅 Plan & list**: plan + shopping list.
6. **Photo:** on **🧺 Pantry** click **Upload photo**, pick a photo of food. Check the list AI found,
   untick anything wrong, click **Add to pantry**, then **🍳 See what I can cook**.

**Admin (Window B)**
7. **Users:** click **Block** next to kamal@test.com. In Window A click any tab:
   "account is blocked". Click **Unblock**, then log in again in Window A.

**Live alert (both windows)**
8. Window B: **Simulate AI outage**.
9. Window A: click **Suggest recipes** 3 times. Yellow notice = fallback to the recipe book.
10. Window B: within ~15 s a **red 🚨 alert banner** appears
   (`AI fallback rate, Value: 100%, Threshold: > 30%`). Or click **Check alerts now**.
11. Window B: **Stop AI outage**. Window A: Suggest again, ✨ AI recipes are back.

Optional: open http://localhost:8000/api/v1/greeting (project page from Assignment 2).

---

## Reset before the real presentation

Practice leaves accounts behind, and an alert only fires once per 5 minutes. To start clean,
in Tab 1 press **Ctrl + C**, then:

```
rm fridgechef.db                       (Windows: del fridgechef.db)
python -m uvicorn app.main:app --port 8000
```

---

## Tests and AI evaluation (optional)

In `backend` with `.venv` active:
```
python -m pytest -q          # 13 tests, all should pass
python -m eval.run_eval      # AI test on 20 pantries, about 3 min, writes eval/results.md
```

---

## If something goes wrong

| Problem | Fix |
| --- | --- |
| `npm: command not found` | Node.js is not installed. See step 1, then reopen Terminal. |
| `command not found: python` | Use `python3` (before `.venv` is active). |
| "Wrong email or password" | That account doesn't exist yet. Click **Sign up** first. |
| "Email is already registered" | Log in instead, or reset the database (see above). |
| Recipes always say "Recipe book" (no ✨ AI) | Gemini key missing or wrong in `backend/.env`, or wrong model. Fix it, then restart Tab 1. |
| Page loads but shows errors | Tab 1 (backend) is not running. Start it again. |
| No alert banner | It fires once per 5 min. Reset the database and restart Tab 1. |
| Port already in use | An old copy is still running. Close old Terminal windows, or restart the Mac. |
