"""
app/repositories/plan_repository.py

Same "dumb persistence, no business rules" philosophy as
user_repository.py -- see that file's docstring for the full reasoning.

The one new idea here: `create_diet_plan` and `create_workout_plan`
each take an ALREADY-FULLY-BUILT ORM object graph (a DietPlan with its
.meals list already populated, or a WorkoutPlan with .exercises already
populated) and persist the whole thing in one `db.add()` + `db.commit()`.
SQLAlchemy's cascade behavior (configured via `relationship(...,
cascade="all, delete-orphan")` back in the models) means saving the
parent automatically inserts all the children too -- you never need to
loop and insert each Meal individually.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.diet_plan import DietPlan
from app.models.enums import PlanStatus
from app.models.workout_plan import WorkoutPlan


async def create_diet_plan(db: AsyncSession, diet_plan: DietPlan) -> DietPlan:
    db.add(diet_plan)
    await db.commit()
    return diet_plan


async def create_workout_plan(db: AsyncSession, workout_plan: WorkoutPlan) -> WorkoutPlan:
    db.add(workout_plan)
    await db.commit()
    return workout_plan


async def get_active_diet_plan(db: AsyncSession, user_id: int) -> DietPlan | None:
    stmt = (
        select(DietPlan)
        .options(selectinload(DietPlan.meals))
        .where(DietPlan.user_id == user_id, DietPlan.status == PlanStatus.ACTIVE)
        .order_by(DietPlan.generated_at.desc())
    )
    result = await db.execute(stmt)
    return result.scalars().first()


async def get_active_workout_plan(db: AsyncSession, user_id: int) -> WorkoutPlan | None:
    stmt = (
        select(WorkoutPlan)
        .options(selectinload(WorkoutPlan.exercises))
        .where(WorkoutPlan.user_id == user_id, WorkoutPlan.status == PlanStatus.ACTIVE)
        .order_by(WorkoutPlan.generated_at.desc())
    )
    result = await db.execute(stmt)
    return result.scalars().first()
