"""
app/api/v1/endpoints/plans.py

Same "thin wrapper" philosophy as users.py -- read that file's docstring
first. The one new idea here is nesting the route under
`/users/{user_id}/plans/...`: the URL itself communicates the
relationship ("plans belong to a user") without needing a separate
"whose plan is this" query param. This is a standard REST convention
worth knowing: model ownership/hierarchy in the URL path.
"""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.repositories import plan_repository, user_repository
from app.schemas.plan import DietPlanRead, GeneratedPlanResponse, WorkoutPlanRead
from app.services import plan_service

router = APIRouter(prefix="/users/{user_id}/plans", tags=["plans"])


async def _get_user_or_404(user_id: int, db: AsyncSession):
    user = await user_repository.get_by_id(db, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


@router.post("/generate", response_model=GeneratedPlanResponse, status_code=status.HTTP_201_CREATED)
async def generate_plan(user_id: int, db: AsyncSession = Depends(get_db)) -> GeneratedPlanResponse:
    """
    Triggers the exact same pipeline as console.py: fetch the user's
    active goal + profile -> compute calorie/macro targets -> call
    Gemini -> save both plans. This is the ONE endpoint in the whole API
    that costs real money/quota (it calls Gemini), so it's a POST
    (an action with a side effect), never a GET.
    """
    user = await _get_user_or_404(user_id, db)
    try:
        diet_plan, workout_plan = await plan_service.generate_weekly_plans(
            db, user, today=date.today()
        )
    except plan_service.ProfileIncompleteError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except plan_service.NoActiveGoalError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return GeneratedPlanResponse(
        diet_plan=DietPlanRead.model_validate(diet_plan),
        workout_plan=WorkoutPlanRead.model_validate(workout_plan),
    )


@router.get("/diet", response_model=DietPlanRead)
async def get_active_diet_plan(user_id: int, db: AsyncSession = Depends(get_db)) -> DietPlanRead:
    await _get_user_or_404(user_id, db)
    diet_plan = await plan_repository.get_active_diet_plan(db, user_id)
    if diet_plan is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="No active diet plan for this user"
        )
    return DietPlanRead.model_validate(diet_plan)


@router.get("/workout", response_model=WorkoutPlanRead)
async def get_active_workout_plan(
    user_id: int, db: AsyncSession = Depends(get_db)
) -> WorkoutPlanRead:
    await _get_user_or_404(user_id, db)
    workout_plan = await plan_repository.get_active_workout_plan(db, user_id)
    if workout_plan is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="No active workout plan for this user"
        )
    return WorkoutPlanRead.model_validate(workout_plan)
