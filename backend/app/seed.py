from sqlalchemy.orm import Session

from .auth import hash_password
from .config import ADMIN_EMAIL, ADMIN_PASSWORD
from .models import Recipe, RecipeIngredient, User

RECIPES = [
    ("Tomato Omelette", 10, "easy", ["egg", "tomato", "salt", "oil"],
     ["Beat the eggs with salt.", "Fry chopped tomato in oil for 2 minutes.", "Add eggs and cook until set."]),
    ("Fried Rice", 20, "easy", ["rice", "egg", "onion", "carrot", "oil"],
     ["Fry onion and carrot in oil.", "Add cooked rice and stir.", "Push aside, scramble the egg, mix together."]),
    ("Pasta with Tomato Sauce", 25, "easy", ["pasta", "tomato", "garlic", "oil", "cheese"],
     ["Boil pasta.", "Cook garlic and tomato in oil for 10 minutes.", "Mix with pasta, top with cheese."]),
    ("Chicken and Potatoes", 50, "medium", ["chicken", "potato", "onion", "oil", "salt"],
     ["Cut potatoes and onion.", "Season chicken with salt.", "Bake everything with oil at 200C for 45 minutes."]),
    ("Greek Salad", 10, "easy", ["tomato", "cucumber", "onion", "cheese", "oil"],
     ["Chop the vegetables.", "Add cheese.", "Dress with oil."]),
    ("Pancakes", 20, "easy", ["flour", "milk", "egg", "sugar"],
     ["Whisk flour, milk, egg and sugar.", "Pour into a hot pan.", "Flip when bubbles appear."]),
    ("Lentil Soup", 40, "easy", ["lentils", "onion", "carrot", "tomato", "salt"],
     ["Fry onion and carrot.", "Add lentils, tomato and water.", "Simmer 30 minutes and season."]),
    ("Chicken Rice Bowl", 30, "medium", ["chicken", "rice", "onion", "garlic", "oil"],
     ["Cook rice.", "Fry chicken with onion and garlic.", "Serve chicken over rice."]),
    ("Potato Soup", 35, "easy", ["potato", "onion", "milk", "butter", "salt"],
     ["Fry onion in butter.", "Add potatoes and water, boil 20 minutes.", "Add milk, blend, season."]),
    ("Cheese Toast", 8, "easy", ["bread", "cheese", "butter"],
     ["Butter the bread.", "Add cheese.", "Toast in a pan until the cheese melts."]),
]


def seed(db: Session) -> None:
    if not db.query(User).filter_by(email=ADMIN_EMAIL).first():
        db.add(User(email=ADMIN_EMAIL, password_hash=hash_password(ADMIN_PASSWORD), role="admin"))
    if db.query(Recipe).count() == 0:
        for title, minutes, diff, ings, steps in RECIPES:
            r = Recipe(title=title, minutes=minutes, difficulty=diff, steps="\n".join(steps), source="seed")
            r.ingredients = [RecipeIngredient(name=i) for i in ings]
            db.add(r)
    db.commit()
