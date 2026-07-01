"""
app/schemas/plan.py

WHY THESE SAME CLASSES ARE USED TWICE (AI OUTPUT SHAPE + API RESPONSE SHAPE):
--------------------------------------------------------------------------------
`AIGeneratedPlan` below isn't just a response schema -- we hand this
EXACT Pydantic class to Gemini as a `response_schema`. Gemini's "JSON
mode" then GUARANTEES its reply matches this shape byte-for-byte (field
names, types, required-ness). This is the single biggest reason to
prefer real LLM structured-output features over "please reply in JSON"
prompt begging: a malformed AI reply becomes a Python ValidationError
you catch, not a silent bug three layers downstream.

Splitting calorie math OUT of the AI's job is a deliberate design
choice too: we calculate `daily_calorie_target` and macros ourselves
(see app/services/calorie_calculator.py) using real, deterministic
formulas, and only ask the AI to fill in the CREATIVE part (actual meal
names/descriptions and exercises) that hits those numbers. Never let an
LLM compute something you can compute exactly and deterministically --
it will get arithmetic subtly wrong sometimes. Use it for what it's
actually good at: creative, structured content generation.
"""

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import MealType


class MealOut(BaseModel):
    day_number: int = Field(ge=1, le=7, description="1 = day one of this week's plan")
    meal_type: MealType
    name: str
    description: str
    calories: int = Field(ge=0)
    protein_g: int = Field(ge=0)
    carbs_g: int = Field(ge=0)
    fat_g: int = Field(ge=0)


class ExerciseOut(BaseModel):
    day_number: int = Field(ge=1, le=7)
    name: str
    sets: int = Field(ge=1, le=20)
    reps: int = Field(ge=1, le=100)
    rest_seconds: int = Field(ge=0, le=600)
    notes: str = ""


class AIGeneratedPlan(BaseModel):
    """The exact JSON shape we force Gemini to return via response_schema.
    One week (7 days) of meals + exercises, built around calorie/macro
    targets WE computed and handed to it in the prompt."""

    meals: list[MealOut]
    exercises: list[ExerciseOut]


class MealRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    day_number: int
    meal_type: MealType
    name: str
    description: str | None
    calories: int
    protein_g: int
    carbs_g: int
    fat_g: int


class ExerciseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    day_number: int
    name: str
    sets: int
    reps: int
    rest_seconds: int
    notes: str | None


class DietPlanRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    daily_calorie_target: int
    daily_protein_g: int
    daily_carbs_g: int
    daily_fat_g: int
    meals: list[MealRead]


class WorkoutPlanRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    exercises: list[ExerciseRead]


class GeneratedPlanResponse(BaseModel):
    """What POST /users/{id}/plans/generate hands back: both plans it
    just created, in one response, so a client doesn't need two round
    trips to see the whole thing it just asked for."""

    diet_plan: DietPlanRead
    workout_plan: WorkoutPlanRead
