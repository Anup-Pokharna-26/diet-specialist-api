"""
app/models/goal.py

WHY IS Goal ITS OWN TABLE, NOT COLUMNS ON UserProfile?
--------------------------------------------------------
A user's PHYSICAL attributes (height, weight-right-now) are singular --
you have exactly one current height. But a user's GOALS are a sequence
over time: "lose 5kg by June", then later "build muscle over 3 months".

Modeling this as a one-to-MANY (one User -> many Goal rows) with a
`status` column (see GoalStatus enum) is how you represent "history +
one current state" in a relational database. This is the single most
reusable pattern in backend interviews: whenever you hear "a user's X
changes over time and we need to keep old ones", the answer is a child
table + status/timestamp columns, NEVER overwriting a single column.

WHY duration_weeks INSTEAD OF JUST start_date/end_date?
---------------------------------------------------------
We store BOTH. `duration_weeks` is what the USER types in ("I want to
do this in 8 weeks") -- capturing their actual intent. `start_date` and
`end_date` are computed once at creation time and stored, so every later
query ("is this goal still active?", "how many days are left?") is a
simple date comparison instead of recomputing `start_date + duration_weeks`
every time. This trades a little redundancy for a lot of query simplicity
-- a deliberate, common denormalization.
"""

from datetime import date

from sqlalchemy import Date, Enum, ForeignKey, Numeric, SmallInteger
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base
from app.models.enums import GoalStatus, GoalType
from app.models.mixins import TimestampMixin


class Goal(Base, TimestampMixin):
    __tablename__ = "goals"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)

    goal_type: Mapped[GoalType] = mapped_column(Enum(GoalType, name="goal_type_enum"), nullable=False)
    target_weight_kg: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)

    # SmallInteger: Postgres SMALLINT is 2 bytes (range -32768..32767) --
    # plenty for "number of weeks" and cheaper than a full 4-byte INTEGER.
    # Picking the right-sized integer type is a small thing interviewers
    # notice; it signals you think about storage, not just "make it work".
    duration_weeks: Mapped[int] = mapped_column(SmallInteger, nullable=False)

    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)

    status: Mapped[GoalStatus] = mapped_column(
        Enum(GoalStatus, name="goal_status_enum"), default=GoalStatus.ACTIVE, nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="goals")
    diet_plans: Mapped[list["DietPlan"]] = relationship(back_populates="goal")
    workout_plans: Mapped[list["WorkoutPlan"]] = relationship(back_populates="goal")

    def __repr__(self) -> str:
        return f"<Goal id={self.id} type={self.goal_type} status={self.status}>"
