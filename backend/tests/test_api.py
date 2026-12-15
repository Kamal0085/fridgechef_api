import json
import os

os.environ["DATABASE_URL"] = "sqlite:///./test_fridgechef.db"
os.environ["GEMINI_API_KEY"] = ""

import pytest
from fastapi.testclient import TestClient

from app import ai, monitoring
from app.db import Base, engine
from app.main import app

API = "/api/v1"


@pytest.fixture()
def c():
    Base.metadata.drop_all(engine)
    monitoring.reset()
    ai.SIMULATE_OUTAGE["on"] = False
    with TestClient(app) as client:
        yield client
    Base.metadata.drop_all(engine)


def user_headers(c, email="cook@test.com"):
    r = c.post(f"{API}/auth/register", json={"email": email, "password": "password123"})
    assert r.status_code == 201
    return {"Authorization": f"Bearer {r.json()['data']['accessToken']}"}


def admin_headers(c):
    r = c.post(f"{API}/auth/login", json={"email": "admin@fridgechef.app", "password": "Admin12345"})
    return {"Authorization": f"Bearer {r.json()['data']['accessToken']}"}


def add(c, h, name, qty=1, expiry="2027-01-10"):
    return c.post(f"{API}/ingredients", json={"name": name, "quantity": qty, "expiryDate": expiry}, headers=h)


# UC1
def test_register_login_and_errors(c):
    user_headers(c)
    r = c.post(f"{API}/auth/register", json={"email": "cook@test.com", "password": "password123"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "CONFLICT"
    assert c.post(f"{API}/auth/login", json={"email": "cook@test.com", "password": "password123"}).status_code == 200
    r = c.post(f"{API}/auth/login", json={"email": "cook@test.com", "password": "nope"})
    assert r.status_code == 401 and r.json()["success"] is False
    assert c.get(f"{API}/ingredients").json()["error"]["code"] == "UNAUTHORIZED"


# UC2 - same contract and validation as Assignment 2
def test_ingredient_crud_and_validation(c):
    h = user_headers(c)
    r = add(c, h, " Eggs ", 6)
    assert r.status_code == 201
    item = r.json()["data"]
    assert item["name"] == "Eggs" and item["id"].startswith("ingredient_") and item["expiryDate"] == "2027-01-10"

    bad = c.post(f"{API}/ingredients", json={"name": "A", "quantity": -1, "expiryDate": "bad", "ownerId": "x"}, headers=h)
    assert bad.status_code == 400
    fields = {d["field"] for d in bad.json()["error"]["details"]}
    assert fields == {"name", "quantity", "expiryDate", "ownerId"}
    assert add(c, h, "eggs", 2).status_code == 409

    r = c.put(f"{API}/ingredients/{item['id']}", json={"name": "Eggs", "quantity": 3, "expiryDate": "2027-01-12"}, headers=h)
    assert r.json()["data"]["quantity"] == 3
    lst = c.get(f"{API}/ingredients", headers=h).json()
    assert lst["meta"]["total"] == 1
    assert c.get(f"{API}/ingredients/ingredient_999", headers=h).status_code == 404


def test_other_users_item_is_403_and_admin_sees_all(c):
    h1 = user_headers(c)
    h2 = user_headers(c, "other@test.com")
    item_id = add(c, h1, "Milk").json()["data"]["id"]
    r = c.get(f"{API}/ingredients/{item_id}", headers=h2)
    assert r.status_code == 403 and r.json()["error"]["code"] == "FORBIDDEN"
    assert c.delete(f"{API}/ingredients/{item_id}", headers=h2).status_code == 403
    assert c.get(f"{API}/ingredients", headers=admin_headers(c)).json()["meta"]["total"] == 1
    assert c.delete(f"{API}/ingredients/{item_id}", headers=h1).status_code == 200


# UC3 - AI success path (Gemini replaced by a fake)
def test_ai_suggestions_valid_output(c, monkeypatch):
    h = user_headers(c)
    add(c, h, "Eggs", 4)
    fake = json.dumps({"recipes": [{"title": "Boiled Eggs", "minutes": 10, "difficulty": "easy",
                                    "ingredients": ["egg", "salt"], "steps": ["Boil eggs 9 min."]}]})
    monkeypatch.setattr(ai, "call_gemini", lambda pantry: fake)
    d = c.post(f"{API}/recipes/suggestions", headers=h).json()["data"]
    assert d["usedAi"] is True
    assert d["recipes"][0]["missing"] == ["salt"]


# UC3 - AI output fails the checks -> safe fallback
def test_ai_bad_output_falls_back(c, monkeypatch):
    h = user_headers(c)
    add(c, h, "Eggs", 4)
    add(c, h, "Tomatoes", 2)
    monkeypatch.setattr(ai, "call_gemini", lambda pantry: "not json")
    d = c.post(f"{API}/recipes/suggestions", headers=h).json()["data"]
    assert d["usedAi"] is False
    assert d["recipes"][0]["title"] == "Tomato Omelette"


def test_output_check_rejects_unrelated_recipe():
    raw = json.dumps({"recipes": [{"title": "Beef Stew", "minutes": 90, "difficulty": "hard",
                                   "ingredients": ["beef"], "steps": ["Stew it."]}]})
    with pytest.raises(ai.AIError):
        ai.check_output(raw, ["egg"])


# UC4
def test_meal_plan_and_shopping_list(c):
    h = user_headers(c)
    add(c, h, "Eggs", 4)
    add(c, h, "Tomatoes", 2)
    recipes = c.post(f"{API}/recipes/suggestions", headers=h).json()["data"]["recipes"]
    assert c.post(f"{API}/meal-plan", json={"recipeId": recipes[0]["id"], "day": 0}, headers=h).status_code == 201
    assert c.post(f"{API}/meal-plan", json={"recipeId": recipes[0]["id"], "day": 0}, headers=h).status_code == 200
    assert c.post(f"{API}/meal-plan", json={"recipeId": recipes[0]["id"], "day": 9}, headers=h).status_code == 400
    assert c.get(f"{API}/shopping-list", headers=h).json()["data"] == ["oil", "salt"]


# UC5 - roles checked on the server
def test_admin_only_and_block(c):
    h = user_headers(c)
    assert c.get(f"{API}/admin/users", headers=h).status_code == 403
    a = admin_headers(c)
    users = c.get(f"{API}/admin/users", headers=a).json()["data"]
    cook = next(u for u in users if u["email"] == "cook@test.com")
    assert c.patch(f"{API}/admin/users/{cook['id']}", json={"blocked": True}, headers=a).status_code == 200
    assert c.get(f"{API}/ingredients", headers=h).json()["error"]["code"] == "ACCOUNT_BLOCKED"
    assert c.post(f"{API}/auth/login", json={"email": "cook@test.com", "password": "password123"}).status_code == 403


# Monitoring
def test_ai_outage_fires_alert_with_metric_value_threshold(c):
    h = user_headers(c)
    add(c, h, "Eggs", 4)
    a = admin_headers(c)
    c.post(f"{API}/admin/ai-outage", json={"on": True}, headers=a)
    for _ in range(3):
        c.post(f"{API}/recipes/suggestions", headers=h)
    fired = c.post(f"{API}/admin/alerts/check", headers=a).json()["data"]["fired"]
    assert any("AI fallback rate" in m and "Value: 100%" in m and "Threshold: > 30%" in m for m in fired)
    assert c.post(f"{API}/admin/alerts/check", headers=a).json()["data"]["fired"] == []


def test_greeting_page_and_unknown_route(c):
    r = c.get(f"{API}/greeting")
    assert r.status_code == 200 and "Group 17" in r.text
    assert c.get(f"{API}/nope").json()["error"]["code"] == "NOT_FOUND"


# UC6 - photo scan (Gemini replaced by a fake)
IMG = __import__("base64").b64encode(b"\xff\xd8\xff" + b"0" * 300).decode()


def test_photo_scan_reads_ingredients(c, monkeypatch):
    h = user_headers(c)
    fake = json.dumps({"ingredients": [{"name": "eggs", "quantity": 6}, {"name": "Eggs", "quantity": 2},
                                       {"name": "tomatoes", "quantity": 3}]})
    monkeypatch.setattr(ai, "call_gemini_vision", lambda img, mime: fake)
    r = c.post(f"{API}/ingredients/scan", json={"image": IMG, "mimeType": "image/jpeg"}, headers=h)
    d = r.json()["data"]
    assert r.status_code == 200 and d["usedAi"] is True
    assert d["ingredients"] == [{"name": "Eggs", "quantity": 6.0}, {"name": "Tomatoes", "quantity": 3.0}]
    # nothing is saved until the user confirms
    assert c.get(f"{API}/ingredients", headers=h).json()["meta"]["total"] == 0


def test_photo_scan_bad_output_falls_back_to_manual(c, monkeypatch):
    h = user_headers(c)
    monkeypatch.setattr(ai, "call_gemini_vision", lambda img, mime: "I see some food!")
    d = c.post(f"{API}/ingredients/scan", json={"image": IMG, "mimeType": "image/png"}, headers=h).json()["data"]
    assert d["usedAi"] is False and d["ingredients"] == [] and "by hand" in d["fallbackReason"]


def test_photo_scan_validates_input(c):
    h = user_headers(c)
    assert c.post(f"{API}/ingredients/scan", json={"image": IMG, "mimeType": "image/gif"}, headers=h).status_code == 400
    assert c.post(f"{API}/ingredients/scan", json={"image": "!" * 200, "mimeType": "image/jpeg"}, headers=h).status_code == 400
    assert c.post(f"{API}/ingredients/scan", json={"image": IMG, "mimeType": "image/jpeg"}).status_code == 401
