"""
app/models/workout_plan.py

Mirrors diet_plan.py's shape exactly on purpose: WorkoutPlan (header) +
WorkoutExercise (line items). Once you understand ONE header/line-item
pair, you understand both -- and in a real interview, pointing out "I
modeled DietPlan and WorkoutPlan the same way because they're the same
underlying pattern" is exactly the kind of consistency reviewers look
for. Re-read the comments in diet_plan.py; they apply here too.

The one new thing here is `rest_seconds` and `sets`/`reps` -- fields
specific to exercises rather than meals. Otherwise, same JSONB-for-raw-AI-
output + structured-columns-for-what-you-query approach.
"""

from datetime import date, datetime

from sqlalchemy import Date, Enum, ForeignKey, SmallInteger, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base
from app.models.enums import PlanStatus
from app.models.mixins import TimestampMixin


class WorkoutPlan(Base, TimestampMixin):
    __tablename__ = "workout_plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    goal_id: Mapped[int | None] = mapped_column(
        ForeignKey("goals.id", ondelete="SET NULL"), nullable=True
    )

    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)

    status: Mapped[PlanStatus] = mapped_column(
        Enum(PlanStatus, name="workout_plan_status_enum"), default=PlanStatus.ACTIVE, nullable=False
    )
    generated_at: Mapped[datetime] = mapped_column(nullable=False)
    ai_raw_response: Mapped[dict] = mapped_column(JSONB, nullable=True)

    user: Mapped["User"] = relationship(back_populates="workout_plans")
    goal: Mapped["Goal | None"] = relationship(back_populates="workout_plans")
    exercises: Mapped[list["WorkoutExercise"]] = relationship(
        back_populates="workout_plan",
        cascade="all, delete-orphan",
        order_by="WorkoutExercise.day_number",
    )

    def __repr__(self) -> str:
        return f"<WorkoutPlan id={self.id} user_id={self.user_id} status={self.status}>"


class WorkoutExercise(Base, TimestampMixin):
    __tablename__ = "workout_exercises"

    id: Mapped[int] = mapped_column(primary_key=True)
    workout_plan_id: Mapped[int] = mapped_column(
        ForeignKey("workout_plans.id", ondelete="CASCADE"), nullable=False
    )

    day_number: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    sets: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    reps: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    rest_seconds: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    notes: Mapped[str] = mapped_column(String(500), nullable=True)

    workout_plan: Mapped["WorkoutPlan"] = relationship(back_populates="exercises")

    def __repr__(self) -> str:
        return f"<WorkoutExercise id={self.id} day={self.day_number} name={self.name!r}>"
