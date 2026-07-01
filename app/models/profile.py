"""
app/models/profile.py

WHY A SEPARATE user_profiles TABLE (1-to-1 with users)?
--------------------------------------------------------
This is a classic "1-to-1 relationship" modeling decision. You could put
height/weight/gender directly on `users`. We didn't, because:

- It keeps the auth table (`users`) small and stable -- it's read on
  every single authenticated request (to verify the token), so keeping
  it lean matters.
- Physical/lifestyle data is optional at signup and filled in later
  (classic "onboarding flow" UX) -- modeling it as a separate row that
  may or may not exist yet (`user.profile` can be None) maps naturally
  to "has this user finished onboarding?"

HOW THE 1-TO-1 IS ENFORCED AT THE DATABASE LEVEL:
--------------------------------------------------
`user_id` is both a FOREIGN KEY (points at users.id) AND has
`unique=True`. The foreign key alone would only give you a 1-to-MANY
relationship (many profiles could point at one user). Adding the unique
constraint is what makes Postgres physically reject a second profile row
for the same user -- the database enforces the 1-to-1, not just our
Python code.
"""

from datetime import date

from sqlalchemy import Date, Enum, ForeignKey, Numeric
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base
from app.models.enums import ActivityLevel, DietPreference, Gender, WorkType
from app.models.mixins import TimestampMixin


class UserProfile(Base, TimestampMixin):
    __tablename__ = "user_profiles"

    id: Mapped[int] = mapped_column(primary_key=True)

    # ondelete="CASCADE" -> if the parent User row is deleted, Postgres
    # itself deletes this row too (a DB-level safety net that backs up
    # the Python-side cascade="all, delete-orphan" on the User model).
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )

    date_of_birth: Mapped[date] = mapped_column(Date, nullable=False)
    gender: Mapped[Gender] = mapped_column(Enum(Gender, name="gender_enum"), nullable=False)

    # WHY Numeric INSTEAD OF Float FOR PHYSICAL MEASUREMENTS?
    # Float (Postgres `double precision`) uses binary floating point,
    # which can introduce tiny rounding errors (0.1 + 0.2 != 0.3 in
    # binary float math). For money, that's a well-known interview
    # trap ("never use float for currency"). Body measurements have the
    # same class of problem, just lower stakes -- Numeric(5, 2) stores
    # EXACT decimal values (up to 5 digits total, 2 after the decimal
    # point, e.g. 999.99), so 72.50 kg is stored as exactly 72.50, always.
    height_cm: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    current_weight_kg: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)

    activity_level: Mapped[ActivityLevel] = mapped_column(
        Enum(ActivityLevel, name="activity_level_enum"), nullable=False
    )
    work_type: Mapped[WorkType] = mapped_column(
        Enum(WorkType, name="work_type_enum"), nullable=False
    )
    diet_preference: Mapped[DietPreference] = mapped_column(
        Enum(DietPreference, name="diet_preference_enum"), nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="profile")

    def __repr__(self) -> str:
        return f"<UserProfile user_id={self.user_id} weight={self.current_weight_kg}kg>"
