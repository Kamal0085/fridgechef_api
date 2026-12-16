from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class PlanIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    recipeId: int
    day: int = Field(ge=0, le=6)  # 0 = Monday


class BlockIn(BaseModel):
    blocked: bool


# ---- Schema the AI output must follow (output check) ----
class AIRecipe(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    minutes: int = Field(gt=0, le=240)
    difficulty: Literal["easy", "medium", "hard"]
    ingredients: list[str] = Field(min_length=1, max_length=20)
    steps: list[str] = Field(min_length=1, max_length=15)


class AIResponse(BaseModel):
    recipes: list[AIRecipe] = Field(min_length=1, max_length=3)


class ScanItem(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    quantity: float = Field(gt=0, le=100000)


class ScanResponse(BaseModel):
    ingredients: list[ScanItem] = Field(max_length=40)


class ScanIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    image: str = Field(min_length=100)             # base64, no "data:" prefix
    mimeType: str
