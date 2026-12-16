# FridgeChef – Use Cases

Every use case below is shown in the live demo.

## UC1 – Sign up and log in
- **Actor:** Visitor / registered user
- **Goal:** Get a personal account so the pantry and plan are saved.
- **Main steps:** 1. User opens the app and picks "Sign up". 2. Enters email and password (min 8 chars). 3. Server checks the email is free, stores a bcrypt hash, returns a token. 4. User lands on the Pantry page.
- **Error / alternative paths:** Email already used → 409 "Email is already registered". Wrong password at login → "Wrong email or password" (counted for the failed-login metric). Blocked account → "Account is blocked".
- **Result:** User is logged in; the token is sent with every request.

## UC2 – Manage pantry
- **Actor:** User
- **Goal:** Keep an up-to-date list of what is in the fridge.
- **Main steps:** 1. User types an ingredient name, quantity and expiry date. 2. Server validates and saves it (`POST /api/v1/ingredients`, same rules as Assignment 2). 3. User changes the quantity with +/– or deletes it.
- **Error / alternative paths:** Quantity ≤ 0, name shorter than 2 characters or a bad date → rejected by the server (400 VALIDATION_ERROR with field details). Same ingredient twice → 409 "already in your pantry". Another user's ingredient → 403. Item expiring within 2 days is highlighted.
- **Result:** Pantry list is stored in the database for this user only.

## UC3 – Get AI recipe suggestions
- **Actor:** User (AI service: Gemini)
- **Goal:** Find out what can be cooked from the pantry.
- **Main steps:** 1. User clicks "Suggest recipes". 2. Backend sends the pantry to Gemini. 3. Output is checked (valid JSON, schema, each recipe uses a pantry item). 4. Up to 3 recipes are shown with ✓ have / ✗ missing ingredients.
- **Error / alternative paths:** Empty pantry → "Add some ingredients first". Gemini down, slow (>10 s) or output fails checks → fallback: best matches from the built-in recipe book, with a yellow notice. Each fallback is counted for the AI fallback-rate metric.
- **Result:** User sees recipes they can cook now.

## UC4 – Plan the week and get a shopping list
- **Actor:** User
- **Goal:** Plan dinners and know what to buy.
- **Main steps:** 1. On a recipe card user picks a day and clicks "Add to meal plan". 2. Plan page shows Mon–Sun. 3. Shopping list shows ingredients of planned recipes that are not in the pantry.
- **Error / alternative paths:** Day already has a recipe → it is replaced (one dinner per day, enforced by a unique constraint). All ingredients already owned → "You have everything for your plan".
- **Result:** Weekly plan and shopping list saved per user.

## UC5 – Admin manages users and watches system health
- **Actor:** Administrator
- **Goal:** Keep the service safe and working.
- **Main steps:** 1. Admin logs in and opens the Admin tab. 2. Sees users and blocks/unblocks one. 3. Sees live metrics with thresholds; a red banner appears when an alert fires.
- **Error / alternative paths:** A normal user calling an admin endpoint → 403 (role checked on the server). Admin tries to block themselves → refused. A blocked user's existing token stops working immediately.
- **Result:** Bad accounts are blocked; problems are seen and alerted.

## UC6 – Add ingredients from a photo
- **Actor:** User (AI service: Gemini)
- **Goal:** Fill the pantry quickly without typing every item.
- **Main steps:** 1. On the Pantry page the user clicks "Upload photo" and picks or takes a photo of the fridge or groceries. 2. The browser shrinks the photo and sends it to the backend (`POST /api/v1/ingredients/scan`). 3. The backend asks Gemini which ingredients it sees and checks the answer (valid JSON, schema, no duplicates). 4. The user sees the list, unticks or fixes wrong items and sets an expiry date. 5. "Add to pantry" saves the ticked items. 6. "See what I can cook" opens Recipes and suggests recipes straight away, showing how many can be cooked right now and how many need more items.
- **Error / alternative paths:** Not an image, unsupported type or larger than 5 MB → 400 error. Gemini fails, times out (20 s) or returns an invalid answer → notice "We couldn't read this photo. Please add your ingredients by hand." (counted for the AI fallback-rate metric). No food in the photo → "No food found". An item already in the pantry → skipped with a message.
- **Result:** Confirmed ingredients are in the pantry and the user sees recipes they can make.
