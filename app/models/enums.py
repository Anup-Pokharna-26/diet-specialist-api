"""
app/models/enums.py

WHY A SEPARATE ENUMS FILE?
--------------------------
Several models need the same kind of "pick one of a fixed set of values"
field (e.g. gender, activity level, diet preference). Python's built-in
`enum.Enum` gives us two things a plain string column never would:

1. TYPE SAFETY IN PYTHON: `ActivityLevel.MODERATE` autocompletes in your
   editor and typos are caught before you even run the code. A raw string
   like "moderat" would silently pass until it hit the database.

2. A REAL POSTGRES ENUM TYPE: SQLAlchemy maps `enum.Enum` to Postgres'
   native ENUM type. Postgres then REJECTS any row that tries to insert
   a value outside the allowed set -- a database-level guarantee, not
   just an application-level one. This is a common interview question:
   "how do you enforce a fixed set of valid values in a relational
   database?" Answer: a native enum type (or a CHECK constraint).

Keeping all enums in one file (rather than inside each model file) makes
them easy to import from anywhere (models, schemas, services) without
circular-import headaches.
"""

import enum


class Gender(str, enum.Enum):
    """`str, enum.Enum` (a "str enum") means these values behave like
    strings everywhere -- they serialize cleanly to JSON in API responses
    without extra config, while still being a real Enum in Python."""

    MALE = "male"
    FEMALE = "female"
    OTHER = "other"


class ActivityLevel(str, enum.Enum):
    """How much the user moves in daily life, OUTSIDE of dedicated
    workouts. This directly feeds the calorie-calculation formula
    (TDEE = BMR * activity multiplier) that the AI prompt will use."""

    SEDENTARY = "sedentary"  # little to no exercise, desk job
    LIGHT = "light"  # light exercise 1-3 days/week
    MODERATE = "moderate"  # moderate exercise 3-5 days/week
    ACTIVE = "active"  # hard exercise 6-7 days/week
    VERY_ACTIVE = "very_active"  # physical job + hard exercise


class WorkType(str, enum.Enum):
    """Occupation-driven activity, separate from ActivityLevel because a
    user can have a desk job but still work out hard after hours, or a
    physical job but do zero deliberate exercise. We want both signals."""

    DESK_JOB = "desk_job"
    LIGHT_PHYSICAL = "light_physical"  # e.g. teacher, retail, on feet often
    HEAVY_PHYSICAL = "heavy_physical"  # e.g. construction, warehouse
    STUDENT = "student"
    UNEMPLOYED = "unemployed"


class DietPreference(str, enum.Enum):
    VEGETARIAN = "vegetarian"
    NON_VEGETARIAN = "non_vegetarian"
    EGGETARIAN = "eggetarian"  # vegetarian + eggs
    VEGAN = "vegan"
    FLEXITARIAN = "flexitarian"  # mostly vegetarian, occasional meat


class GoalType(str, enum.Enum):
    LOSE_WEIGHT = "lose_weight"
    GAIN_WEIGHT = "gain_weight"
    MAINTAIN_WEIGHT = "maintain_weight"
    BUILD_MUSCLE = "build_muscle"


class GoalStatus(str, enum.Enum):
    """A user might set a goal, abandon it, or complete it. We keep the
    row instead of deleting it -- history matters (see PlanStatus note
    in diet_plan.py for the same reasoning)."""

    ACTIVE = "active"
    COMPLETED = "completed"
    ABANDONED = "abandoned"


class MealType(str, enum.Enum):
    BREAKFAST = "breakfast"
    LUNCH = "lunch"
    DINNER = "dinner"
    SNACK = "snack"


class PlanStatus(str, enum.Enum):
    """AI-generated plans are never deleted when replaced -- we mark the
    old one ARCHIVED and create a new ACTIVE one. Why keep history? Two
    reasons: (1) users can look back at past plans, (2) if the AI ever
    produces a bad plan, you have an audit trail to debug from."""

    ACTIVE = "active"
    COMPLETED = "completed"
    ARCHIVED = "archived"
