# FridgeChef API v1 Documentation

Base URL: `http://127.0.0.1:8000`

This continues the Assignment 2 documentation. The ingredient endpoints, fields, validation, response format and error codes are unchanged. What changed: data is now stored in a database (it no longer resets on restart), and the fixed mock tokens were replaced by real accounts and login.

## Authentication and access control

1. Create an account with `POST /api/v1/auth/register` or log in with `POST /api/v1/auth/login`.
2. Both return `accessToken` (a JWT, valid 12 hours).
3. Send it on every other request: `Authorization: Bearer <accessToken>`.

| Role | Can do |
|---|---|
| `user` | Manage their own ingredients, get recipe suggestions, manage their own meal plan |
| `admin` | Everything a user can, plus read/update/delete any ingredient, list and block users, see metrics |

The role is read from the database on every request, not trusted from the client. A blocked user's token stops working immediately (`403 ACCOUNT_BLOCKED`).

Same rule as Assignment 2: if a regular user requests another user's ingredient, the API returns **403 Forbidden**, not 404, so the client can tell an authorization failure apart from an ID that does not exist. `ownerId` is set by the server.

## JSON response format (unchanged)

Success: `success`, `message`, `data` (lists also have `meta` with `total`, `page`, `perPage`).

```json
{"success":true,"message":"Ingredient retrieved successfully.","data":{"id":"ingredient_1","name":"Tomatoes","quantity":4,"expiryDate":"2026-12-21","ownerId":"user_2"}}
```

Error: `success:false` and `error` with `code` and `message`. Validation errors also have `details`.

```json
{"success":false,"error":{"code":"VALIDATION_ERROR","message":"Invalid ingredient data.","details":[{"field":"quantity","message":"Quantity must be a positive number no greater than 100000."}]}}
```

## Auth

### `POST /api/v1/auth/register`
Body: `{"email": "kamal@test.com", "password": "password123"}` (password 8–72 characters).
`201` → `data: {"accessToken": "...", "role": "user", "email": "kamal@test.com"}`.
Errors: `400 VALIDATION_ERROR` (bad email, short password), `409 CONFLICT` (email already registered).

### `POST /api/v1/auth/login`
Body: `{"email": "...", "password": "..."}`. `200` → same `data` as register.
Errors: `401 UNAUTHORIZED` (wrong email or password, counted by the failed-logins metric), `403 ACCOUNT_BLOCKED`.

## Ingredients (unchanged contract)

| Field | On POST / PUT | Validation |
|---|---|---|
| `name` | Required | String, trimmed, 2–80 characters; unique per user (case-insensitive) |
| `quantity` | Required | Number greater than 0 and at most 100000 |
| `expiryDate` | Required | Existing calendar date in `YYYY-MM-DD` format |
| `id` | Response only | `ingredient_<n>`, set by the server |
| `ownerId` | Response only | `user_<n>`, set by the server |

Unknown fields are rejected with `400 VALIDATION_ERROR`. `PUT` requires all three fields.

| Method | Path | Success | Errors |
|---|---|---|---|
| GET | `/api/v1/ingredients` | `200`, list + `meta` (users: own items; admin: all) | 401 |
| GET | `/api/v1/ingredients/{id}` | `200`, one ingredient | 401, 403, 404 |
| POST | `/api/v1/ingredients` | `201`, new ingredient | 400, 401, 409 (same name already in pantry) |
| PUT | `/api/v1/ingredients/{id}` | `200`, updated ingredient | 400, 401, 403, 404, 409 |
| DELETE | `/api/v1/ingredients/{id}` | `200`, `data: null` | 401, 403, 404 |

## Scan ingredients from a photo (AI)

### `POST /api/v1/ingredients/scan`
Body: `{"image": "<base64 JPEG/PNG/WebP, no data: prefix>", "mimeType": "image/jpeg"}` (max 5 MB; the web app shrinks photos to 1280 px first).
Nothing is saved: the client shows the list, the user confirms, then each item is added with `POST /api/v1/ingredients`.
`200` → `data: {"ingredients": [{"name": "Eggs", "quantity": 6}], "usedAi": true, "fallbackReason": null}`.
If Gemini fails, times out (20 s) or its answer fails the checks: `200` with `ingredients: []`, `usedAi: false` and a `fallbackReason` asking the user to add items by hand.
Errors: `400 VALIDATION_ERROR` (wrong type, bad base64, too large), `401`.

## Recipe suggestions (AI)

### `POST /api/v1/recipes/suggestions`
No body. Uses the caller's pantry.
`200` → `data: {"recipes": [...], "usedAi": true|false, "fallbackReason": null|"..."}`.
Each recipe: `id`, `title`, `minutes`, `difficulty`, `steps[]`, `ingredients[]`, `source` (`ai` or `seed`), `missing[]` (ingredients the user does not have).
If Gemini fails, times out (10 s) or its answer fails the output checks, the API still answers `200` with the best matches from the built-in recipe book and `usedAi: false`.
Errors: `400 EMPTY_PANTRY`, `401`.

## Meal plan and shopping list

| Method | Path | Body | Success | Errors |
|---|---|---|---|---|
| GET | `/api/v1/meal-plan` | – | `200`, list of `{id, day, recipe}` (day 0 = Monday) | 401 |
| POST | `/api/v1/meal-plan` | `{"recipeId": 3, "day": 0}` | `201` new entry, `200` if that day's dinner was replaced | 400 (day not 0–6), 401, 404 (recipe) |
| DELETE | `/api/v1/meal-plan/{id}` | – | `200`, `data: null` | 401, 404 |
| GET | `/api/v1/shopping-list` | – | `200`, list of ingredient names missing for the plan | 401 |

## Admin

| Method | Path | Body | Success |
|---|---|---|---|
| GET | `/api/v1/admin/users` | – | list of `{id, email, role, isBlocked}` |
| PATCH | `/api/v1/admin/users/{id}` | `{"blocked": true}` | updated user (`400` if admin blocks themselves) |
| GET | `/api/v1/admin/metrics` | – | `{metrics[], alerts[], aiOutageSimulated}` |
| POST | `/api/v1/admin/ai-outage` | `{"on": true}` | turns the AI outage simulation on/off (for the demo) |
| POST | `/api/v1/admin/alerts/check` | – | checks all alert rules now, `{fired: [...]}` |

All admin endpoints return `401` without a token and `403 FORBIDDEN` for non-admins.

## Other

| Method | Path | Description |
|---|---|---|
| GET | `/api/v1/greeting` | Public HTML project page (from Assignment 2), now also shows database status |
| GET | `/health` | `{"status": "ok"}` or `{"status": "db_down"}` |

## HTTP errors and response codes

| HTTP | Error code | Meaning |
|---|---|---|
| 400 | `VALIDATION_ERROR` | Missing or invalid fields, wrong types, invalid JSON |
| 400 | `EMPTY_PANTRY` / `BAD_REQUEST` | Suggestions with no ingredients / admin blocking themselves |
| 401 | `UNAUTHORIZED` | Missing or invalid token, or wrong login |
| 403 | `FORBIDDEN` | Another user's ingredient, or admin-only endpoint |
| 403 | `ACCOUNT_BLOCKED` | The account was blocked by an admin |
| 404 | `NOT_FOUND` | ID or endpoint does not exist |
| 405 | `METHOD_NOT_ALLOWED` | Unsupported HTTP method for a path |
| 409 | `CONFLICT` | Email already registered, or ingredient name already in pantry |
| 500 | `INTERNAL_ERROR` | Unexpected server error (counted by the server-errors metric) |
