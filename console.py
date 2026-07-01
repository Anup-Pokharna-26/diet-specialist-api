"""
console.py (project root)

WHY A CONSOLE ENTRY POINT BEFORE ANY HTTP ROUTES EXIST?
-----------------------------------------------------------
The whole point of the layered architecture (models -> repositories ->
services -> ???) is that the "???" -- however the user actually talks
to the app -- is interchangeable. Today it's this console script asking
questions with `input()`. Later (Day 5) it'll be FastAPI routes calling
the EXACT SAME service functions (`user_service.onboard_user`,
`plan_service.generate_weekly_plans`). Building the console version
first proves the backend/database/AI stack works end-to-end BEFORE
adding HTTP, JWT auth, request validation, and all the other concerns
a real API brings -- one variable changing at a time, which is exactly
how you debug a new stack without getting lost.

This script talks to services and repositories ONLY -- never to
SQLAlchemy or the Gemini SDK directly. If this script had to import
`select(...)` or `google.genai` itself, that would be a sign the
layering broke down.

RUN THIS WITH:
    venv\\Scripts\\python.exe console.py      (Windows)
    ./venv/bin/python console.py               (macOS/Linux)
"""

import asyncio
from datetime import date, datetime

from app.db.session import AsyncSessionLocal
from app.models.enums import ActivityLevel, DietPreference, Gender, GoalType, WorkType
from app.repositories import user_repository
from app.schemas.user import GoalCreate, ProfileCreate, UserOnboardingRequest
from app.services import plan_service, user_service


def _prompt_enum(label: str, enum_cls) -> object:
    options = list(enum_cls)
    print(f"\n{label}:")
    for i, opt in enumerate(options, start=1):
        print(f"  {i}. {opt.value}")
    while True:
        raw = input(f"Choose 1-{len(options)}: ").strip()
        if raw.isdigit() and 1 <= int(raw) <= len(options):
            return options[int(raw) - 1]
        print("Invalid choice, try again.")


def _prompt_float(label: str) -> float:
    while True:
        raw = input(f"{label}: ").strip()
        try:
            return float(raw)
        except ValueError:
            print("Please enter a number.")


def _prompt_int(label: str) -> int:
    while True:
        raw = input(f"{label}: ").strip()
        if raw.isdigit():
            return int(raw)
        print("Please enter a whole number.")


def _prompt_date(label: str) -> date:
    while True:
        raw = input(f"{label} (YYYY-MM-DD): ").strip()
        try:
            return datetime.strptime(raw, "%Y-%m-%d").date()
        except ValueError:
            print("Please use format YYYY-MM-DD, e.g. 1998-05-20.")


def collect_onboarding_input() -> UserOnboardingRequest:
    print("=== Diet Specialist — New User Onboarding ===")
    email = input("Email: ").strip()
    password = input("Password (min 8 chars): ").strip()
    full_name = input("Full name: ").strip()

    print("\n-- Your body & lifestyle --")
    date_of_birth = _prompt_date("Date of birth")
    gender = _prompt_enum("Gender", Gender)
    height_cm = _prompt_float("Height (cm)")
    current_weight_kg = _prompt_float("Current weight (kg)")
    activity_level = _prompt_enum("Activity level outside of workouts", ActivityLevel)
    work_type = _prompt_enum("Work type", WorkType)
    diet_preference = _prompt_enum("Diet preference", DietPreference)

    print("\n-- Your goal --")
    goal_type = _prompt_enum("Goal type", GoalType)
    target_weight_kg = _prompt_float("Target weight (kg)")
    duration_weeks = _prompt_int("Duration (weeks)")

    return UserOnboardingRequest(
        email=email,
        password=password,
        full_name=full_name,
        profile=ProfileCreate(
            date_of_birth=date_of_birth,
            gender=gender,
            height_cm=height_cm,
            current_weight_kg=current_weight_kg,
            activity_level=activity_level,
            work_type=work_type,
            diet_preference=diet_preference,
        ),
        goal=GoalCreate(
            goal_type=goal_type,
            target_weight_kg=target_weight_kg,
            duration_weeks=duration_weeks,
        ),
    )


def print_plans(diet_plan, workout_plan) -> None:
    print("\n" + "=" * 60)
    print("YOUR WEEKLY DIET PLAN")
    print("=" * 60)
    print(
        f"Daily target: {diet_plan.daily_calorie_target} kcal | "
        f"{diet_plan.daily_protein_g}g protein / "
        f"{diet_plan.daily_carbs_g}g carbs / "
        f"{diet_plan.daily_fat_g}g fat"
    )
    meals_by_day: dict[int, list] = {}
    for meal in diet_plan.meals:
        meals_by_day.setdefault(meal.day_number, []).append(meal)

    for day in sorted(meals_by_day):
        print(f"\n--- Day {day} ---")
        for meal in sorted(meals_by_day[day], key=lambda m: m.meal_type.value):
            print(
                f"  [{meal.meal_type.value.upper()}] {meal.name} "
                f"({meal.calories} kcal, P{meal.protein_g}/C{meal.carbs_g}/F{meal.fat_g})"
            )
            if meal.description:
                print(f"      {meal.description}")

    print("\n" + "=" * 60)
    print("YOUR WEEKLY WORKOUT PLAN")
    print("=" * 60)
    exercises_by_day: dict[int, list] = {}
    for ex in workout_plan.exercises:
        exercises_by_day.setdefault(ex.day_number, []).append(ex)

    for day in sorted(exercises_by_day):
        print(f"\n--- Day {day} ---")
        for ex in exercises_by_day[day]:
            print(f"  {ex.name}: {ex.sets} sets x {ex.reps} reps (rest {ex.rest_seconds}s)")
            if ex.notes:
                print(f"      {ex.notes}")


async def main() -> None:
    async with AsyncSessionLocal() as db:
        email = input("Existing user email (leave blank to sign up new): ").strip()
        today = date.today()

        if email:
            user = await user_repository.get_by_email(db, email)
            if user is None:
                print(f"No user found for {email}. Let's sign you up instead.\n")
                email = ""

        if not email:
            request = collect_onboarding_input()
            try:
                user = await user_service.onboard_user(db, request, today=today)
            except user_service.EmailAlreadyRegisteredError as exc:
                print(f"\nError: {exc}")
                return
            print(f"\nWelcome, {user.full_name}! Account created (id={user.id}).")

        print("\nGenerating your personalized weekly diet + workout plan with Gemini...")
        try:
            diet_plan, workout_plan = await plan_service.generate_weekly_plans(
                db, user, today=today
            )
        except (plan_service.NoActiveGoalError, plan_service.ProfileIncompleteError) as exc:
            print(f"\nCannot generate a plan: {exc}")
            return

        print_plans(diet_plan, workout_plan)


if __name__ == "__main__":
    asyncio.run(main())
