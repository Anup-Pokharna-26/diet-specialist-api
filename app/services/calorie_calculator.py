"""
app/services/calorie_calculator.py

WHY DOES THIS FILE EXIST, AND WHY DOES services/ CALL app/models/enums
DIRECTLY INSTEAD OF THE AI?
------------------------------------------------------------------------
This is pure, deterministic math -- the same formula every nutritionist
app uses. We compute it ourselves in Python rather than asking Gemini
"what should my calorie target be?" for one reason: LLMs are not
calculators. They can get arithmetic subtly wrong, and even when right,
a non-deterministic answer to a deterministic question is a liability
you don't need. Rule of thumb for any AI-integrated app: if a plain
formula can compute it exactly, compute it in code; save the AI for the
part that's genuinely generative (meal ideas, exercise variety).

THE MATH, EXPLAINED (this is real interview-adjacent domain knowledge):
--------------------------------------------------------------------------
1. BMR (Basal Metabolic Rate) -- calories your body burns at total rest,
   just keeping organs running. We use the Mifflin-St Jeor equation,
   the most widely validated formula in modern nutrition science:

       men:   BMR = 10*weight_kg + 6.25*height_cm - 5*age + 5
       women: BMR = 10*weight_kg + 6.25*height_cm - 5*age - 161

2. TDEE (Total Daily Energy Expenditure) -- BMR multiplied by an
   activity factor, giving "calories burned in a normal day including
   movement/exercise":

       TDEE = BMR * activity_multiplier

3. Goal adjustment -- to lose weight you need a calorie DEFICIT; to gain,
   a SURPLUS. 1 kg of body fat is ~7700 kcal. So "lose X kg over Y weeks"
   translates directly into "how many fewer calories per day":

       daily_deficit_or_surplus = (target_weight_change_kg * 7700) / (weeks * 7)

   We then floor the final target at a safe minimum (1200 kcal/day) --
   going lower is medically inadvisable and a real app should always
   guard against a formula producing a dangerous number.

4. Macros -- once we know total daily calories, we split them into
   protein/carbs/fat using a standard 30/40/30 ratio (a reasonable
   general default; a real product might let this vary by goal type).
   Converting grams <-> calories uses the fixed energy density of each
   macronutrient: protein = 4 kcal/g, carbs = 4 kcal/g, fat = 9 kcal/g.
"""

from dataclasses import dataclass
from datetime import date

from app.models.enums import ActivityLevel, Gender, GoalType

# One of the most common real-world magic numbers in nutrition science:
# roughly 7700 kcal of energy is stored per kilogram of body fat.
KCAL_PER_KG_BODYFAT = 7700

MIN_SAFE_DAILY_CALORIES = 1200

ACTIVITY_MULTIPLIERS: dict[ActivityLevel, float] = {
    ActivityLevel.SEDENTARY: 1.2,
    ActivityLevel.LIGHT: 1.375,
    ActivityLevel.MODERATE: 1.55,
    ActivityLevel.ACTIVE: 1.725,
    ActivityLevel.VERY_ACTIVE: 1.9,
}

# kcal per gram, by macronutrient -- fixed physical/chemical constants,
# not something that varies by person.
PROTEIN_KCAL_PER_G = 4
CARBS_KCAL_PER_G = 4
FAT_KCAL_PER_G = 9


@dataclass
class CalorieTargets:
    daily_calories: int
    daily_protein_g: int
    daily_carbs_g: int
    daily_fat_g: int


def _age_in_years(date_of_birth: date, as_of: date) -> int:
    years = as_of.year - date_of_birth.year
    had_birthday_this_year = (as_of.month, as_of.day) >= (date_of_birth.month, date_of_birth.day)
    if not had_birthday_this_year:
        years -= 1
    return years


def calculate_bmr(*, gender: Gender, weight_kg: float, height_cm: float, age_years: int) -> float:
    base = 10 * weight_kg + 6.25 * height_cm - 5 * age_years
    if gender == Gender.MALE:
        return base + 5
    if gender == Gender.FEMALE:
        return base - 161
    # Gender.OTHER: no validated sex-specific constant exists, so we
    # average the male/female offsets as a documented, honest compromise
    # rather than silently defaulting to one or the other.
    return base + (5 + -161) / 2


def calculate_daily_targets(
    *,
    gender: Gender,
    date_of_birth: date,
    height_cm: float,
    current_weight_kg: float,
    activity_level: ActivityLevel,
    goal_type: GoalType,
    target_weight_kg: float,
    duration_weeks: int,
    as_of: date,
) -> CalorieTargets:
    age = _age_in_years(date_of_birth, as_of)
    bmr = calculate_bmr(
        gender=gender, weight_kg=current_weight_kg, height_cm=height_cm, age_years=age
    )
    tdee = bmr * ACTIVITY_MULTIPLIERS[activity_level]

    weight_change_kg = target_weight_kg - current_weight_kg
    total_days = duration_weeks * 7
    daily_calorie_adjustment = (weight_change_kg * KCAL_PER_KG_BODYFAT) / total_days

    if goal_type == GoalType.MAINTAIN_WEIGHT:
        daily_calorie_adjustment = 0

    daily_calories = round(tdee + daily_calorie_adjustment)
    daily_calories = max(daily_calories, MIN_SAFE_DAILY_CALORIES)

    protein_kcal = daily_calories * 0.30
    carbs_kcal = daily_calories * 0.40
    fat_kcal = daily_calories * 0.30

    return CalorieTargets(
        daily_calories=daily_calories,
        daily_protein_g=round(protein_kcal / PROTEIN_KCAL_PER_G),
        daily_carbs_g=round(carbs_kcal / CARBS_KCAL_PER_G),
        daily_fat_g=round(fat_kcal / FAT_KCAL_PER_G),
    )
