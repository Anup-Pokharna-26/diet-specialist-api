"""
app/models/mixins.py

WHY A MIXIN FOR TIMESTAMPS?
----------------------------
Almost every table wants `created_at` / `updated_at`. Copy-pasting those
two columns into every model file works, but the moment you want to
change HOW they behave (e.g. switch time zones, add an index), you'd
have to edit every single model. A mixin means you define the behavior
ONCE and every model that needs it just inherits it.

This is basic DRY (Don't Repeat Yourself), but the specific technique
here -- a small class with no __tablename__ of its own, meant to be
combined with Base via multiple inheritance -- is a very common
SQLAlchemy pattern. Recognizing "mixin" as a term is worth knowing for
interviews across any ORM (Django has the exact same concept).
"""

from datetime import datetime

from sqlalchemy import func
from sqlalchemy.orm import Mapped, mapped_column


class TimestampMixin:
    """Adds created_at / updated_at to any model that inherits it.

    `server_default=func.now()` means POSTGRES itself fills in the value
    (via the SQL function `now()`), not Python. Why let the DB do it
    instead of Python's `datetime.utcnow()`? Because the database clock
    is a single source of truth -- if you ever have multiple app servers
    with slightly different clocks, DB-side timestamps stay consistent.

    `onupdate=func.now()` on updated_at means: every time SQLAlchemy
    issues an UPDATE for this row, it automatically refreshes this
    column -- you never have to remember to set it manually.
    """

    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now(), nullable=False
    )

