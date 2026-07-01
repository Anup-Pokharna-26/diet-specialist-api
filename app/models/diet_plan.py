"""
app/models/diet_plan.py

TWO TABLES HERE: DietPlan (the "header") and Meal (the "line items").
-----------------------------------------------------------------------
This is the exact same shape as an e-commerce "Order" + "OrderItem", or
an invoice + line items -- one of the most common relational patterns
that exists. DietPlan holds info about the WHOLE plan (calorie target,
date range). Meal holds one specific meal on one specific day of that
plan. A single DietPlan has MANY Meal rows (one-to-many).

Why not store the whole plan as one big JSON blob on DietPlan instead of
a separate Meal table? Because if a user wants to say "swap out just
Tuesday's lunch", you need to update ONE ROW, not rewrite an entire JSON
blob and hope you don't corrupt the rest of it. Relational rows are
individually addressable; a JSON blob is all-or-nothing to update.
That said, look at `ai_raw_response` below -- we DO use JSONB there,
deliberately, for a different reason explained inline.

WHY jsonb FOR ai_raw_response?
--------------------------------
We store the FULL, unprocessed response from Gemini alongside the
structured Meal rows we parse out of it. This is a real production
pattern: structured columns for what you QUERY on (calories, dates),
plus a raw JSONB "everything else" column for what you might need
LATER but don't want to force into rigid columns today (e.g. the AI's
reasoning, alternative meal suggestions, tips). JSONB (not plain JSON)
is Postgres-specific: it stores data in a parsed binary format, which
makes it both smaller on disk AND queryable with indexes (e.g. you
could later index into raw_response->>'notes'). This trade-off --
"structured columns for what you filter/sort on, JSONB for flexible
extra data" -- is a very common senior-level schema design answer.
"""

from datetime import date, datetime

from sqlalchemy import Date, Enum, ForeignKey, Numeric, SmallInteger, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base
from app.models.enums import MealType, PlanStatus
from app.models.mixins import TimestampMixin


class DietPlan(Base, TimestampMixin):
    __tablename__ = "diet_plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)

    # nullable=True here on purpose: a plan can exist even if its
    # originating Goal was later deleted -- history of "what was I eating"
    # shouldn't vanish just because the goal object went away.
    # ondelete="SET NULL" tells Postgres: if the Goal row is deleted,
    # don't delete this DietPlan -- just null out goal_id.
    goal_id: Mapped[int | None] = mapped_column(
        ForeignKey("goals.id", ondelete="SET NULL"), nullable=True
    )

    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)

    daily_calorie_target: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    daily_protein_g: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    daily_carbs_g: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    daily_fat_g: Mapped[int] = mapped_column(SmallInteger, nullable=False)

    status: Mapped[PlanStatus] = mapped_column(
        Enum(PlanStatus, name="diet_plan_status_enum"), default=PlanStatus.ACTIVE, nullable=False
    )

    # The AI call happens once; this records WHEN, separate from
    # created_at (created_at is "when the row was inserted", which is
    # nearly the same moment here, but keeping them conceptually
    # distinct avoids confusion once you add regeneration/editing later).
    generated_at: Mapped[datetime] = mapped_column(nullable=False)

    ai_raw_response: Mapped[dict] = mapped_column(JSONB, nullable=True)

    user: Mapped["User"] = relationship(back_populates="diet_plans")
    goal: Mapped["Goal | None"] = relationship(back_populates="diet_plans")
    meals: Mapped[list["Meal"]] = relationship(
        back_populates="diet_plan", cascade="all, delete-orphan", order_by="Meal.day_number"
    )

    def __repr__(self) -> str:
        return f"<DietPlan id={self.id} user_id={self.user_id} status={self.status}>"


class Meal(Base, TimestampMixin):
    __tablename__ = "meals"

    id: Mapped[int] = mapped_column(primary_key=True)
    diet_plan_id: Mapped[int] = mapped_column(
        ForeignKey("diet_plans.id", ondelete="CASCADE"), nullable=False
    )

    # day_number: 1 = first day of the plan, 2 = second day, etc.
    # We use a relative day number (not an absolute date) so the SAME
    # plan structure could be reused/cloned without rewriting every date.
    day_number: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    meal_type: Mapped[MealType] = mapped_column(Enum(MealType, name="meal_type_enum"), nullable=False)

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(String(1000), nullable=True)

    calories: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    protein_g: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    carbs_g: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    fat_g: Mapped[int] = mapped_column(SmallInteger, nullable=False)

    diet_plan: Mapped["DietPlan"] = relationship(back_populates="meals")

    def __repr__(self) -> str:
        return f"<Meal id={self.id} day={self.day_number} type={self.meal_type}>"
