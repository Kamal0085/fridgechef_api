# AI-Use Disclosure – FridgeChef

CSCI 3509 Introduction to Software Engineering · Group 17
Ismayil Aliyev · Kamal Hasanov · Ahmad Taghiyev

## 1. AI tools used

| Tool | Purpose |
| --- | --- |
| **Claude (Anthropic)** | Assistance with syntax corrections, code formatting and organization, as well as design, documentation|
| **Google Gemini (gemini-3.5-flash-lite)** | Part of the product itself: it suggests recipes and reads ingredients from photos. This is the app's AI feature, not a development aid. |

## 2. Where AI was used

During development, we used Claude as a supporting tool to correct syntax errors, improve formatting and make the code more organized and readable. The team was responsible for writing and implementing the code and its logic.

- **Backend code:** our team extended the Assignment 2 API with the database models and constraints, registration and login (bcrypt, JWT, user/admin roles), recipe suggestions and photo scanning with Gemini (prompts, output checks, fallbacks), meal plan and shopping list, admin endpoints, and monitoring and alert rules. 
- **Frontend code:** we did React + Tailwind interface, including the photo upload and review screen, the admin page and the alert banner. Claude assisted with syntax, formatting, code organization and the later visual redesign.
- **Tests and evaluation:** our team wrote the 13 automated tests and the AI evaluation script (20 test pantries), using Claude for syntax corrections, formatting and organization.
- **Documentation (Claude):** We wrote initial documentation, including the README, run guide, API documentation and alert runbook. Claude assisted with improving the wording, formatting and organization.
- **Learning and debugging (Claude):** we had help learning contents through claude, we sometimes reached a deadend in the code and claude helped us progress further, we repracticed our coding skills, fixing setup problems, and preparing each member for their part of the presentation.

## 3. How we checked the output

- **Automated tests:** we ran `pytest`. All 13 tests pass, covering login, server-side validation, the 403 rule, admin-only access, AI output checks, AI fallback, photo scanning, meal plan and shopping list, and alert firing.
- **Manual testing:** we ran the backend and frontend on our laptops and went through every use case in the browser, including error paths: duplicate email, wrong password, negative quantity, blocked user, and an empty pantry.
- **AI feature measured:** we ran the evaluation on 20 test pantries with our own Gemini key. 100% of answers passed our output checks (0% fallback), with a 1.87 s average response time (5.18 s maximum).
- **Real AI problems found and fixed:** the evaluation first showed 0% because the original Gemini model had been shut down. We read the error, switched to a current model, and re-ran the evaluation.
- **Photo scan:** we tested it with real food photos and checked the detected ingredients before adding them.
- **Monitoring:** we triggered the simulated AI outage and confirmed the alert appeared live with the metric, value and threshold.
- **Security:** we checked that the Gemini key is only in `backend/.env` (git-ignored) and searched the full Git history to confirm that no key was committed.
- **Understanding:** each member reviewed the code and slides for the part they present, asked for explanations of anything unclear, and can explain the design, the code and the decisions behind them.
