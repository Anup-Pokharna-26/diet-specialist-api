"""
app/models/user.py

WHY DOES User STAY THIN?
-------------------------
Notice User only holds identity + auth data (email, password hash, name).
Everything about the user's BODY (weight, height, activity level) lives
in a separate `UserProfile` table, and everything about their GOAL lives
in `Goal`. This is deliberate:

1. SEPARATION OF CONCERNS: "who is this person" (auth) is a different
   concern from "what does their body look like right now" (profile),
   which is different again from "what are they trying to achieve"
   (goal). Mixing all of it into one giant `users` table is the #1 sign
   of a beginner schema.

2. ONE-TO-MANY GROWTH ROOM: a user's PROFILE data changes rarely and
   there's exactly one "current" profile. But a user's GOALS change
   often (lose weight, then later build muscle) -- modeling Goal as its
   own table with a foreign key to User lets a user have MANY goals
   over time (one at a time active, others historical), without ever
   touching the User or Profile table. Interviewers love asking "how
   would you model X evolving over time" -- this is the answer pattern:
   a child table with a foreign key + a status column, not overwriting
   a column in place.

3. PASSWORD HASHING: we NEVER store plaintext passwords. `hashed_password`
   holds a bcrypt hash (via passlib, wired up on the Auth day). Even if
   the database leaks, attackers get unusable hashes, not real passwords.
"""

from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base
from app.models.mixins import TimestampMixin


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)

    # unique=True -> Postgres creates a UNIQUE INDEX automatically, which
    # both enforces "no two users share an email" AND makes login lookups
    # (`WHERE email = ...`) fast. Two birds, one line.
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)

    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)

    # Soft "account enabled" flag. Why not just DELETE a disabled user?
    # Deleting destroys their diet/workout history (via cascade) and
    # loses the audit trail. Flipping a boolean is reversible; deleting
    # a row generally isn't. Prefer soft-disable over hard-delete for
    # any user-facing entity.
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # ---- Relationships (Python-side convenience, not real DB columns) ----
    # `relationship()` doesn't create a column -- it tells SQLAlchemy
    # "when I access user.profile in Python, go fetch the matching row
    # from user_profiles for me." The actual foreign key lives on the
    # OTHER table (UserProfile.user_id), pointing back here.
    #
    # cascade="all, delete-orphan": if a User row is deleted, automatically
    # delete their profile/goals/plans too, instead of leaving orphaned
    # rows pointing at a user_id that no longer exists.
    profile: Mapped["UserProfile | None"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    goals: Mapped[list["Goal"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    diet_plans: Mapped[list["DietPlan"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    workout_plans: Mapped[list["WorkoutPlan"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<User id={self.id} email={self.email!r}>"
