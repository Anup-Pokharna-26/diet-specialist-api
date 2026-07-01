"""
app/services/plan_service.py

THE ORCHESTRATOR: this is where every other piece built so far gets
wired together into the one thing the user actually wants -- "generate
my diet and workout plan." Trace the flow top to bottom:

1. Pull the user's active Goal + Profile (repositories -- pure fetch).
2. Compute exact calorie/macro targets (calorie_calculator -- pure math,
   no AI, no randomness, always the same answer for the same inputs).
3. Ask Gemini to design a creative week of meals/exercises that HIT
   those targets (ai_client -- the one place a network call to a 3rd
   party happens).
4. Assemble the AI's structured response into real ORM objects
   (DietPlan+Meals, WorkoutPlan+Exercises) and persist them
   (plan_repository -- pure save).

Nothing in this file writes SQL, nothing in this file calls the Gemini
SDK directly, and nothing in this file does calorie math inline --
it only CALLS the layers that do. That's what "service = orchestration,
not implementation" means in practice, not just in theory.
"""

from datetime import date, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.diet_plan import DietPlan, Meal
from app.models.enums import GoalStatus, PlanStatus
from app.models.user import User
from app.models.workout_plan import WorkoutExercise, WorkoutPlan
from app.repositories import plan_repository
from app.services import ai_client
from app.services.calorie_calculator import calculate_daily_targets

PLAN_LENGTH_DAYS = 7


class NoActiveGoalError(Exception):
    pass


class ProfileIncompleteError(Exception):
    pass


async def generate_weekly_plans(
    db: AsyncSession, user: User, *, today: date
) -> tuple[DietPlan, WorkoutPlan]:
    if user.profile is None:
        raise ProfileIncompleteError(f"User {user.id} has no profile yet")

    active_goal = next((g for g in user.goals if g.status == GoalStatus.ACTIVE), None)
    if active_goal is None:
        raise NoActiveGoalError(f"User {user.id} has no active goal")

    targets = calculate_daily_targets(
        gender=user.profile.gender,
        date_of_birth=user.profile.date_of_birth,
        height_cm=float(user.profile.height_cm),
        current_weight_kg=float(user.profile.current_weight_kg),
        activity_level=user.profile.activity_level,
        goal_type=active_goal.goal_type,
        target_weight_kg=float(active_goal.target_weight_kg),
        duration_weeks=active_goal.duration_weeks,
        as_of=today,
    )

    ai_plan = await ai_client.generate_weekly_plan(
        diet_preference=user.profile.diet_preference,
        daily_calories=targets.daily_calories,
        daily_protein_g=targets.daily_protein_g,
        daily_carbs_g=targets.daily_carbs_g,
        daily_fat_g=targets.daily_fat_g,
    )

    generated_at = datetime.combine(today, datetime.min.time())
    end_date = today + timedelta(days=PLAN_LENGTH_DAYS - 1)

    diet_plan = DietPlan(
        user_id=user.id,
        goal_id=active_goal.id,
        start_date=today,
        end_date=end_date,
        daily_calorie_target=targets.daily_calories,
        daily_protein_g=targets.daily_protein_g,
        daily_carbs_g=targets.daily_carbs_g,
        daily_fat_g=targets.daily_fat_g,
        status=PlanStatus.ACTIVE,
        generated_at=generated_at,
        ai_raw_response=ai_plan.model_dump(mode="json"),
        meals=[
            Meal(
                day_number=m.day_number,
                meal_type=m.meal_type,
                name=m.name,
                description=m.description,
                calories=m.calories,
                protein_g=m.protein_g,
                carbs_g=m.carbs_g,
                fat_g=m.fat_g,
            )
            for m in ai_plan.meals
        ],
    )

    workout_plan = WorkoutPlan(
        user_id=user.id,
        goal_id=active_goal.id,
        start_date=today,
        end_date=end_date,
        status=PlanStatus.ACTIVE,
        generated_at=generated_at,
        ai_raw_response=ai_plan.model_dump(mode="json"),
        exercises=[
            WorkoutExercise(
                day_number=e.day_number,
                name=e.name,
                sets=e.sets,
                reps=e.reps,
                rest_seconds=e.rest_seconds,
                notes=e.notes,
            )
            for e in ai_plan.exercises
        ],
    )

    diet_plan = await plan_repository.create_diet_plan(db, diet_plan)
    workout_plan = await plan_repository.create_workout_plan(db, workout_plan)

    return diet_plan, workout_plan
