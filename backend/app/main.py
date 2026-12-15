"""FridgeChef API v1.

Grown from the Assignment 2 prototype: same /api/v1 paths, ingredient fields,
response/error format and access rules, now with a real database, real login,
AI recipe suggestions, meal planning, an admin area and monitoring.
"""
import base64
import binascii
import logging
import re
import time
from contextlib import asynccontextmanager
from datetime import date
from html import escape

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from . import ai, monitoring
from .auth import admin_user, create_token, current_user, hash_password, verify_password
from .config import CORS_ORIGINS, MAX_IMAGE_MB
from .db import Base, SessionLocal, engine, get_db
from .errors import ApiError, failure, register_handlers, success
from .models import Ingredient, MealPlanEntry, Recipe, RecipeIngredient, User
from .schemas import BlockIn, LoginIn, PlanIn, RegisterIn, ScanIn
from .seed import seed

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("fridgechef")


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed(db)
    monitoring.start_background_monitor()
    yield


app = FastAPI(title="FridgeChef API", version="2.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])
register_handlers(app)


@app.middleware("http")
async def metrics_middleware(request: Request, call_next):
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        log.exception("Unhandled error on %s", request.url.path)
        response = failure(500, "INTERNAL_ERROR", "An unexpected server error occurred.")
    monitoring.record("request_ms", (time.perf_counter() - start) * 1000)
    if response.status_code >= 500:
        monitoring.record("server_error")
    return response


@app.get("/health")
def health():
    return {"status": "ok" if monitoring.db_up() else "db_down"}


# ---------------- Auth (UC1) - replaces the fixed mock tokens of Assignment 2 ----------------
def _token_data(user: User) -> dict:
    return {"accessToken": create_token(user), "role": user.role, "email": user.email}


@app.post("/api/v1/auth/register")
def register(body: RegisterIn, db: Session = Depends(get_db)):
    email = body.email.lower()
    if db.query(User).filter_by(email=email).first():
        raise ApiError(409, "CONFLICT", "Email is already registered.")
    user = User(email=email, password_hash=hash_password(body.password), role="user")
    db.add(user)
    db.commit()
    return success("Account created successfully.", _token_data(user), status=201)


@app.post("/api/v1/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.query(User).filter_by(email=body.email.lower()).first()
    if not user or not verify_password(body.password, user.password_hash):
        monitoring.record("failed_login")
        raise ApiError(401, "UNAUTHORIZED", "Wrong email or password.")
    if user.is_blocked:
        raise ApiError(403, "ACCOUNT_BLOCKED", "This account is blocked.")
    return success("Logged in successfully.", _token_data(user))


# ---------------- Ingredients (UC2) - same contract as Assignment 2 ----------------
def _ingredient_out(i: Ingredient) -> dict:
    return {"id": f"ingredient_{i.id}", "name": i.name, "quantity": i.quantity,
            "expiryDate": i.expiry_date.isoformat(), "ownerId": f"user_{i.user_id}"}


def _find_ingredient(ingredient_id: str, user: User, db: Session) -> Ingredient:
    match = re.fullmatch(r"ingredient_(\d+)", ingredient_id)
    item = db.get(Ingredient, int(match.group(1))) if match else None
    if item is None:
        raise ApiError(404, "NOT_FOUND", "Ingredient not found.")
    # 403 instead of 404 for someone else's item (decision from Assignment 2)
    if user.role != "admin" and item.user_id != user.id:
        raise ApiError(403, "FORBIDDEN", "You cannot access another user's ingredient.")
    return item


async def validated_body(request: Request) -> dict:
    """Server-side validation, kept from Assignment 2."""
    try:
        body = await request.json()
    except (ValueError, UnicodeDecodeError):
        raise ApiError(400, "VALIDATION_ERROR", "Invalid JSON request body.", [{"field": "body", "message": "A valid JSON object is required."}])
    if not isinstance(body, dict):
        raise ApiError(400, "VALIDATION_ERROR", "Invalid ingredient data.", [{"field": "body", "message": "A JSON object is required."}])

    details = []
    for key in body:
        if key not in ("name", "quantity", "expiryDate"):
            details.append({"field": key, "message": "Unknown or non-editable field."})
    name = body.get("name")
    if not isinstance(name, str) or not 2 <= len(name.strip()) <= 80:
        details.append({"field": "name", "message": "Name must be a string of 2 to 80 characters."})
    quantity = body.get("quantity")
    if isinstance(quantity, bool) or not isinstance(quantity, (int, float)) or not 0 < quantity <= 100000:
        details.append({"field": "quantity", "message": "Quantity must be a positive number no greater than 100000."})
    expiry = body.get("expiryDate")
    parsed = None
    if not isinstance(expiry, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", expiry):
        details.append({"field": "expiryDate", "message": "Expiry date must have the format YYYY-MM-DD."})
    else:
        try:
            parsed = date.fromisoformat(expiry)
        except ValueError:
            details.append({"field": "expiryDate", "message": "Expiry date must be a valid calendar date."})
    if details:
        raise ApiError(400, "VALIDATION_ERROR", "Invalid ingredient data.", details)
    return {"name": name.strip(), "quantity": quantity, "expiry_date": parsed}


def _check_duplicate(db: Session, user_id: int, name: str, exclude_id: int | None = None) -> None:
    q = db.query(Ingredient).filter(Ingredient.user_id == user_id, func.lower(Ingredient.name) == name.lower())
    if exclude_id:
        q = q.filter(Ingredient.id != exclude_id)
    if q.first():
        raise ApiError(409, "CONFLICT", f"'{name}' is already in your pantry. Update it instead.")


@app.get("/api/v1/ingredients")
def list_ingredients(user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = db.query(Ingredient)
    if user.role != "admin":   # admins see everyone's ingredients, as in Assignment 2
        q = q.filter_by(user_id=user.id)
    visible = [_ingredient_out(i) for i in q.order_by(Ingredient.expiry_date).all()]
    return success("Ingredients retrieved successfully.", visible,
                   meta={"total": len(visible), "page": 1, "perPage": max(1, len(visible))})


@app.get("/api/v1/ingredients/{ingredient_id}")
def get_ingredient(ingredient_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return success("Ingredient retrieved successfully.", _ingredient_out(_find_ingredient(ingredient_id, user, db)))


@app.post("/api/v1/ingredients")
async def create_ingredient(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    data = await validated_body(request)
    _check_duplicate(db, user.id, data["name"])
    item = Ingredient(user_id=user.id, **data)
    db.add(item)
    db.commit()
    return success("Ingredient created successfully.", _ingredient_out(item), status=201)


@app.put("/api/v1/ingredients/{ingredient_id}")
async def update_ingredient(ingredient_id: str, request: Request, user: User = Depends(current_user),
                            db: Session = Depends(get_db)):
    item = _find_ingredient(ingredient_id, user, db)
    data = await validated_body(request)
    _check_duplicate(db, item.user_id, data["name"], exclude_id=item.id)
    for k, v in data.items():
        setattr(item, k, v)
    db.commit()
    return success("Ingredient updated successfully.", _ingredient_out(item))


@app.delete("/api/v1/ingredients/{ingredient_id}")
def delete_ingredient(ingredient_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    item = _find_ingredient(ingredient_id, user, db)
    db.delete(item)
    db.commit()
    return success("Ingredient deleted successfully.", None)


# ---------------- Scan ingredients from a photo with AI (UC6) ----------------
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}


@app.post("/api/v1/ingredients/scan")
def scan_ingredients(body: ScanIn, user: User = Depends(current_user)):
    """Read the ingredients in a photo. Nothing is saved here: the user checks the list first."""
    if body.mimeType not in ALLOWED_IMAGE_TYPES:
        raise ApiError(400, "VALIDATION_ERROR", "Unsupported image type.",
                       [{"field": "mimeType", "message": "Use a JPEG, PNG or WebP image."}])
    try:
        size = len(base64.b64decode(body.image, validate=True))
    except (binascii.Error, ValueError):
        raise ApiError(400, "VALIDATION_ERROR", "Invalid image data.",
                       [{"field": "image", "message": "Image must be base64 encoded."}])
    if size > MAX_IMAGE_MB * 1024 * 1024:
        raise ApiError(400, "VALIDATION_ERROR", "Image is too large.",
                       [{"field": "image", "message": f"Image must be at most {MAX_IMAGE_MB} MB."}])

    result, latency, error = ai.scan(body.image, body.mimeType)
    monitoring.record("ai_call")
    monitoring.record("ai_latency_s", latency)
    if result is None:
        monitoring.record("ai_fallback")
        log.warning("AI photo scan failed: %s", error)
        return success("Could not read the photo.", {
            "ingredients": [], "usedAi": False,
            "fallbackReason": "We couldn't read this photo. Please add your ingredients by hand."})
    items = [{"name": i.name, "quantity": i.quantity} for i in result.ingredients]
    message = "Ingredients found in the photo." if items else "No food found in this photo."
    return success(message, {"ingredients": items, "usedAi": True, "fallbackReason": None})


# ---------------- Recipe suggestions with AI (UC3) ----------------
def _have(db: Session, user: User) -> set[str]:
    return {i.name.lower() for i in db.query(Ingredient).filter_by(user_id=user.id).all()}


def _recipe_out(r: Recipe, have: set[str]) -> dict:
    ings = [i.name for i in r.ingredients]
    return {"id": r.id, "title": r.title, "minutes": r.minutes, "difficulty": r.difficulty,
            "steps": r.steps.split("\n"), "ingredients": ings, "source": r.source,
            "missing": [i for i in ings if not ai._matches(i, have)]}


def _fallback(db: Session, have: set[str]) -> list[Recipe]:
    scored = []
    for r in db.query(Recipe).filter_by(source="seed").all():
        matched = sum(1 for i in r.ingredients if ai._matches(i.name, have))
        if matched:
            scored.append((matched / len(r.ingredients), matched, r))
    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return [r for _, _, r in scored[:3]]


@app.post("/api/v1/recipes/suggestions")
def suggest(user: User = Depends(current_user), db: Session = Depends(get_db)):
    have = _have(db, user)
    if not have:
        raise ApiError(400, "EMPTY_PANTRY", "Add some ingredients to your pantry first.")
    pantry = sorted(have)

    result, latency, error = ai.suggest(pantry)
    monitoring.record("ai_call")
    monitoring.record("ai_latency_s", latency)

    if result is not None:
        recipes = []
        for a in result.recipes:
            r = Recipe(title=a.title[:120], minutes=a.minutes, difficulty=a.difficulty,
                       steps="\n".join(a.steps), source="ai")
            r.ingredients = [RecipeIngredient(name=n[:80]) for n in dict.fromkeys(a.ingredients)]
            db.add(r)
            recipes.append(r)
        db.commit()
        monitoring.record("suggestion_served")
        return success("Recipes suggested by AI.", {"recipes": [_recipe_out(r, have) for r in recipes],
                                                    "usedAi": True, "fallbackReason": None})

    monitoring.record("ai_fallback")
    log.warning("AI fallback used: %s", error)
    recipes = _fallback(db, have)
    if recipes:
        monitoring.record("suggestion_served")
    return success("AI unavailable, showing recipe-book matches.",
                   {"recipes": [_recipe_out(r, have) for r in recipes], "usedAi": False,
                    "fallbackReason": "AI unavailable, showing best matches from our recipe book"})


# ---------------- Meal plan + shopping list (UC4) ----------------
def _plan_out(e: MealPlanEntry, have: set[str]) -> dict:
    return {"id": e.id, "day": e.day, "recipe": _recipe_out(e.recipe, have)}


@app.get("/api/v1/meal-plan")
def get_plan(user: User = Depends(current_user), db: Session = Depends(get_db)):
    have = _have(db, user)
    entries = db.query(MealPlanEntry).filter_by(user_id=user.id).order_by(MealPlanEntry.day).all()
    return success("Meal plan retrieved successfully.", [_plan_out(e, have) for e in entries])


@app.post("/api/v1/meal-plan")
def add_plan(body: PlanIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    recipe = db.get(Recipe, body.recipeId)
    if not recipe:
        raise ApiError(404, "NOT_FOUND", "Recipe not found.")
    entry = db.query(MealPlanEntry).filter_by(user_id=user.id, day=body.day).first()
    if entry:   # one dinner per day: replace it
        entry.recipe_id = recipe.id
        status = 200
    else:
        entry = MealPlanEntry(user_id=user.id, recipe_id=recipe.id, day=body.day)
        db.add(entry)
        status = 201
    db.commit()
    db.refresh(entry)
    return success("Meal plan updated successfully.", _plan_out(entry, _have(db, user)), status=status)


@app.delete("/api/v1/meal-plan/{entry_id}")
def delete_plan(entry_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    e = db.query(MealPlanEntry).filter_by(id=entry_id, user_id=user.id).first()
    if not e:
        raise ApiError(404, "NOT_FOUND", "Meal plan entry not found.")
    db.delete(e)
    db.commit()
    return success("Meal plan entry deleted successfully.", None)


@app.get("/api/v1/shopping-list")
def shopping_list(user: User = Depends(current_user), db: Session = Depends(get_db)):
    have = _have(db, user)
    items: dict[str, None] = {}
    for e in db.query(MealPlanEntry).filter_by(user_id=user.id).all():
        for i in e.recipe.ingredients:
            if not ai._matches(i.name, have):
                items[i.name] = None
    return success("Shopping list built successfully.", sorted(items))


# ---------------- Admin (UC5) + monitoring ----------------
def _user_out(u: User) -> dict:
    return {"id": u.id, "email": u.email, "role": u.role, "isBlocked": u.is_blocked}


@app.get("/api/v1/admin/users")
def admin_users(_: User = Depends(admin_user), db: Session = Depends(get_db)):
    return success("Users retrieved successfully.", [_user_out(u) for u in db.query(User).order_by(User.id).all()])


@app.patch("/api/v1/admin/users/{user_id}")
def admin_block(user_id: int, body: BlockIn, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    u = db.get(User, user_id)
    if not u:
        raise ApiError(404, "NOT_FOUND", "User not found.")
    if u.id == admin.id:
        raise ApiError(400, "BAD_REQUEST", "You cannot block yourself.")
    u.is_blocked = body.blocked
    db.commit()
    return success("User updated successfully.", _user_out(u))


@app.get("/api/v1/admin/metrics")
def admin_metrics(_: User = Depends(admin_user)):
    return success("Metrics retrieved successfully.", {
        "metrics": monitoring.snapshot(), "alerts": list(monitoring.sent_alerts),
        "aiOutageSimulated": ai.SIMULATE_OUTAGE["on"]})


class OutageIn(BaseModel):
    on: bool


@app.post("/api/v1/admin/ai-outage")
def admin_outage(body: OutageIn, _: User = Depends(admin_user)):
    ai.SIMULATE_OUTAGE["on"] = body.on
    return success("AI outage simulation updated.", {"aiOutageSimulated": body.on})


@app.post("/api/v1/admin/alerts/check")
def admin_check(_: User = Depends(admin_user)):
    return success("Alert rules checked.", {"fired": monitoring.evaluate()})


# ---------------- Greeting page (from Assignment 2) ----------------
ROUTES = [
    ("POST", "/api/v1/auth/register", "Create an account"),
    ("POST", "/api/v1/auth/login", "Log in and get a token"),
    ("GET", "/api/v1/ingredients", "List accessible pantry ingredients"),
    ("GET", "/api/v1/ingredients/{id}", "Get one ingredient"),
    ("POST", "/api/v1/ingredients", "Add an ingredient"),
    ("PUT", "/api/v1/ingredients/{id}", "Update an ingredient"),
    ("DELETE", "/api/v1/ingredients/{id}", "Remove an ingredient"),
    ("POST", "/api/v1/ingredients/scan", "AI: read ingredients from a photo"),
    ("POST", "/api/v1/recipes/suggestions", "AI recipe suggestions from the pantry"),
    ("GET/POST/DELETE", "/api/v1/meal-plan", "Weekly meal plan"),
    ("GET", "/api/v1/shopping-list", "Missing ingredients for the plan"),
    ("GET/PATCH", "/api/v1/admin/users", "Admin: list and block users"),
    ("GET", "/api/v1/admin/metrics", "Admin: monitoring metrics and alerts"),
    ("GET", "/api/v1/greeting", "Display this page"),
]


@app.get("/api/v1/greeting", response_class=HTMLResponse)
async def greeting():
    members = [
        ("Ismayil Aliyev", "ialiyev23021"),
        ("Kamal Hasanov", "khasanov15271"),
        ("Ahmad Taghiyev", "ataghiyev15190"),
    ]
    member_list = "".join(f"<li><strong>{escape(n)}</strong> ({escape(i)})</li>" for n, i in members)
    route_list = "".join(f"<li><strong>{m}</strong> <code>{escape(p)}</code>: {escape(d)}</li>" for m, p, d in ROUTES)
    status = "API running (v1), database connected" if monitoring.db_up() else "API running, database DOWN"
    return HTMLResponse(f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>FridgeChef API</title><style>
*{{box-sizing:border-box}}body{{margin:0;background:#f2f6f2;color:#183a27;font-family:system-ui,Arial,sans-serif;line-height:1.65}}main{{max-width:840px;margin:40px auto;padding:32px;background:white;border-radius:16px;box-shadow:0 4px 24px #173c2514}}h1{{margin-top:0}}h2{{margin-top:28px}}li{{margin:9px 0;overflow-wrap:anywhere}}code{{background:#edf3ee;padding:3px 6px;border-radius:4px}}.status{{color:#17633a;font-weight:700}}@media(max-width:600px){{main{{margin:12px;padding:20px}}h1{{font-size:1.7rem}}}}
</style></head><body><main><h1>FridgeChef API</h1>
<p>FridgeChef helps students, young professionals, and families use what is in their fridge: track pantry ingredients, get AI recipe suggestions, plan the week and build a shopping list.</p>
<p class="status">Status: {status}</p>
<h2>Team members (Group 17)</h2><ul>{member_list}</ul>
<h2>Available endpoints</h2><ul>{route_list}</ul>
</main></body></html>""", media_type="text/html")
