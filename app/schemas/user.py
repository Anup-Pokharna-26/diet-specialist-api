"""
app/schemas/user.py

WHY SCHEMAS ARE NOT MODELS (the classic "why do you have both" question):
---------------------------------------------------------------------------
`app/models/user.py` describes a ROW IN POSTGRES: it has an `id`,
`hashed_password`, timestamps managed by the database, and relationship
objects that only make sense inside a live SQLAlchemy session.

A Pydantic "schema" describes DATA CROSSING A BOUNDARY -- what a client
is allowed to SEND you, or what you're willing to SEND BACK. Those are
almost never identical to the DB row:

- A signup request should NEVER contain `hashed_password` -- the client
  sends a plaintext `password`; the SERVICE layer hashes it before it
  ever touches a model.
- A response should NEVER include `hashed_password` -- even hashed,
  leaking it in an API response is a real security smell interviewers
  will flag immediately.
- Input needs VALIDATION rules a DB column doesn't express (e.g.
  "password must be at least 8 characters") -- that belongs here, not
  in the model.

Rule of thumb: models = storage shape, schemas = wire shape. They will
drift apart on purpose as the app grows -- that's a feature, not
duplication.
"""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.enums import ActivityLevel, DietPreference, Gender, GoalStatus, GoalType, WorkType


class ProfileCreate(BaseModel):
    date_of_birth: date
    gender: Gender
    height_cm: float = Field(gt=0, le=300, description="Height in centimeters")
    current_weight_kg: float = Field(gt=0, le=500, description="Current weight in kilograms")
    activity_level: ActivityLevel
    work_type: WorkType
    diet_preference: DietPreference


class GoalCreate(BaseModel):
    goal_type: GoalType
    target_weight_kg: float = Field(gt=0, le=500)
    duration_weeks: int = Field(gt=0, le=104, description="How many weeks to reach the goal")


class UserOnboardingRequest(BaseModel):
    """
    One combined schema for the console flow: signing up AND completing
    the profile+goal in a single step. In a real multi-screen app these
    would likely be three separate endpoints/schemas (signup, then
    "complete your profile", then "set a goal") -- we combine them here
    because the console app collects everything in one sitting.
    """

    email: EmailStr
    password: str = Field(min_length=8, description="Plaintext password from the user; hashed before storage")
    full_name: str = Field(min_length=1, max_length=255)
    profile: ProfileCreate
    goal: GoalCreate


class ProfileRead(BaseModel):
    # from_attributes=True lets Pydantic read this straight off a
    # SQLAlchemy ORM object's attributes (obj.height_cm, obj.gender...)
    # instead of requiring a plain dict -- the standard way to convert
    # "model" -> "schema" for a response.
    model_config = ConfigDict(from_attributes=True)

    date_of_birth: date
    gender: Gender
    height_cm: float
    current_weight_kg: float
    activity_level: ActivityLevel
    work_type: WorkType
    diet_preference: DietPreference


class GoalRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    goal_type: GoalType
    target_weight_kg: float
    duration_weeks: int
    start_date: date
    end_date: date
    status: GoalStatus


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    full_name: str
    is_active: bool
    created_at: datetime
    profile: ProfileRead | None = None
    goals: list[GoalRead] = []
