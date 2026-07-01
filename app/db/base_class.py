"""
app/db/base_class.py

WHY THIS EXISTS:
----------------
Every SQLAlchemy model (User, DietPlan, WorkoutPlan...) needs to inherit
from a common "Base" class. That Base class is what SQLAlchemy uses
internally to track "these are all my tables" — and it's also what
Alembic reads to auto-generate migrations by comparing your Python
models against the real database schema.

We define it in its own tiny file (not inside models/) to avoid a classic
beginner trap: circular imports. If Base lived inside, say, models/user.py,
then every other model file importing Base would also accidentally import
the User model, and things get tangled fast. One neutral file, zero
circular import headaches.
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """All ORM models inherit from this. Intentionally left empty --
    it exists purely as a shared registry point."""

    pass
