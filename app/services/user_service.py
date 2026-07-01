"""
app/services/user_service.py

WHY DOES ONBOARDING LOGIC LIVE HERE, NOT IN THE REPOSITORY OR THE
CONSOLE SCRIPT?
--------------------------------------------------------------------
This is the "business rules" layer. Building the User+UserProfile+Goal
object GRAPH -- hashing the password, computing start_date/end_date from
"duration_weeks", deciding these three things belong together as one
onboarding transaction -- is a business decision, not a database
concern (repository) and not a presentation concern (console/API).

If tomorrow you add a REST endpoint `POST /users/onboard` alongside the
console script, both entry points call THIS SAME FUNCTION. That's the
entire point of a service layer: business logic written once, reused
by every interface (console, REST, a future admin CLI, background job,
whatever).
"""

from datetime import date, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models.enums import GoalStatus
from app.models.goal import Goal
from app.models.profile import UserProfile
from app.models.user import User
from app.repositories import user_repository
from app.schemas.user import UserOnboardingRequest


class EmailAlreadyRegisteredError(Exception):
    pass


async def onboard_user(db: AsyncSession, request: UserOnboardingRequest, *, today: date) -> User:
    existing = await user_repository.get_by_email(db, request.email)
    if existing is not None:
        raise EmailAlreadyRegisteredError(f"{request.email} is already registered")

    user = User(
        email=request.email,
        hashed_password=hash_password(request.password),
        full_name=request.full_name,
    )

    user.profile = UserProfile(
        date_of_birth=request.profile.date_of_birth,
        gender=request.profile.gender,
        height_cm=request.profile.height_cm,
        current_weight_kg=request.profile.current_weight_kg,
        activity_level=request.profile.activity_level,
        work_type=request.profile.work_type,
        diet_preference=request.profile.diet_preference,
    )

    end_date = today + timedelta(weeks=request.goal.duration_weeks)
    user.goals.append(
        Goal(
            goal_type=request.goal.goal_type,
            target_weight_kg=request.goal.target_weight_kg,
            duration_weeks=request.goal.duration_weeks,
            start_date=today,
            end_date=end_date,
            status=GoalStatus.ACTIVE,
        )
    )

    return await user_repository.create(db, user)
