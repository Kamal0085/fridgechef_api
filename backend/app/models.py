from datetime import date, datetime, timezone

from sqlalchemy import (
    Boolean, CheckConstraint, Date, DateTime, ForeignKey, Integer, String, Text,
    UniqueConstraint, Float,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('user','admin')", name="ck_user_role"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(10), nullable=False, default="user")
    is_blocked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))

    ingredients = relationship("Ingredient", cascade="all, delete-orphan", back_populates="user")


class Ingredient(Base):
    """Pantry ingredient. Same fields as the Assignment 2 API (name, quantity, expiryDate, ownerId)."""
    __tablename__ = "ingredients"
    __table_args__ = (
        CheckConstraint("quantity > 0 AND quantity <= 100000", name="ck_ingredient_quantity"),
        UniqueConstraint("user_id", "name", name="uq_ingredient_user_name"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False)

    user = relationship("User", back_populates="ingredients")


class Recipe(Base):
    __tablename__ = "recipes"
    __table_args__ = (
        CheckConstraint("minutes > 0 AND minutes <= 240", name="ck_recipe_minutes"),
        CheckConstraint("difficulty IN ('easy','medium','hard')", name="ck_recipe_difficulty"),
        CheckConstraint("source IN ('seed','ai')", name="ck_recipe_source"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    difficulty: Mapped[str] = mapped_column(String(10), nullable=False)
    steps: Mapped[str] = mapped_column(Text, nullable=False)  # newline separated
    source: Mapped[str] = mapped_column(String(10), nullable=False, default="seed")

    ingredients = relationship("RecipeIngredient", cascade="all, delete-orphan", back_populates="recipe")


class RecipeIngredient(Base):
    __tablename__ = "recipe_ingredients"
    __table_args__ = (UniqueConstraint("recipe_id", "name", name="uq_recipe_ingredient"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    recipe_id: Mapped[int] = mapped_column(ForeignKey("recipes.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)

    recipe = relationship("Recipe", back_populates="ingredients")


class MealPlanEntry(Base):
    __tablename__ = "meal_plan_entries"
    __table_args__ = (
        CheckConstraint("day BETWEEN 0 AND 6", name="ck_plan_day"),
        UniqueConstraint("user_id", "day", name="uq_plan_user_day"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    recipe_id: Mapped[int] = mapped_column(ForeignKey("recipes.id", ondelete="CASCADE"), nullable=False)
    day: Mapped[int] = mapped_column(Integer, nullable=False)  # 0 = Monday

    recipe = relationship("Recipe")
