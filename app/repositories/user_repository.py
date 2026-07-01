"""
app/repositories/user_repository.py

WHY REPOSITORIES EXIST (the layer between services and raw SQL):
--------------------------------------------------------------------
Every `select(...)`/`session.add(...)` call in this whole app lives in
`app/repositories/`. Nowhere else. That's the rule.

Why bother? Two concrete payoffs:

1. If you ever need to change HOW a query is written (add an index hint,
   switch a query to raw SQL for performance, add caching), you touch
   ONE function in ONE file. Nothing calling it needs to know or care.

2. Testing: a service that calls `user_repository.get_by_email(...)` can
   be tested by swapping in a FAKE repository that returns canned data
   -- no real database needed. A service with SQL baked directly into
   it can't be tested that way.

This file is intentionally "dumb": every function does ONE query, takes
a `db: AsyncSession`, and returns either an ORM model or None. No
business rules here (e.g. "can this user create a new goal today?") --
that belongs in app/services/.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.user import User


async def get_by_email(db: AsyncSession, email: str) -> User | None:
    """Eager-loads profile + goals in the SAME query via selectinload --
    see the Day 2 README note on why lazy-loading breaks in async
    SQLAlchemy. Whenever a caller will need a relationship, load it
    here, up front, instead of letting it lazy-load later and crash."""
    stmt = (
        select(User)
        .options(selectinload(User.profile), selectinload(User.goals))
        .where(User.email == email)
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def get_by_id(db: AsyncSession, user_id: int) -> User | None:
    stmt = (
        select(User)
        .options(selectinload(User.profile), selectinload(User.goals))
        .where(User.id == user_id)
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def create(db: AsyncSession, user: User) -> User:
    """Takes an already-built (but not yet persisted) User ORM object --
    including its .profile and .goals already attached in Python -- and
    persists the whole graph in one transaction. Building the object
    graph is the SERVICE's job; this function's only job is "save it".

    NOTE: we deliberately do NOT call `db.refresh(user)` here. SQLAlchemy
    already populates `user.id` (via the INSERT ... RETURNING clause)
    during the flush that `commit()` triggers -- no refresh needed for
    that. And because `AsyncSessionLocal` is configured with
    `expire_on_commit=False` (see app/db/session.py), the .profile and
    .goals we attached in Python stay accessible after commit. Calling
    refresh() would EXPIRE those already-loaded relationships, and the
    next access would trigger an implicit lazy-load -- which raises
    `MissingGreenlet` in async SQLAlchemy. We hit this exact bug during
    Day 2 testing; see the README for the full story."""
    db.add(user)
    await db.commit()
    return user
