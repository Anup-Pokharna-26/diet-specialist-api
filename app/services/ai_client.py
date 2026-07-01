"""
app/services/ai_client.py

WHY ISOLATE THE GEMINI SDK BEHIND THIS ONE FILE?
---------------------------------------------------
Nowhere else in the app imports `google.genai` directly. This is the
exact same "isolate the volatile dependency" idea as repositories
isolating SQL: if Gemini's SDK changes its API (it already has, a lot --
notice we had to upgrade from 0.3.0 to 1.75.0 mid-project when the old
version couldn't handle nested Pydantic schemas), or if you ever swap
to a different provider (OpenAI, Claude, a local model), you change
ONE file. Every caller just imports `generate_weekly_plan(...)` and
doesn't know or care which AI vendor is behind it.

WHY response_schema INSTEAD OF "PLEASE REPLY IN JSON" PROMPTING?
--------------------------------------------------------------------
Passing a Pydantic class as `response_schema` (with
`response_mime_type="application/json"`) makes Gemini's API layer
CONSTRAIN token generation so the output is guaranteed to match that
schema -- required fields present, correct types, correct enum values.
`response.parsed` then hands you back an already-validated instance of
that exact Pydantic class. Compare that to string-parsing free-form text
hoping the model "behaved" -- structured output eliminates a whole
category of "AI returned malformed JSON" bugs.
"""

import asyncio

from google import genai
from google.genai import types

from app.core.config import get_settings
from app.models.enums import DietPreference
from app.schemas.plan import AIGeneratedPlan

_settings = get_settings()

# One client, created once at import time (like the DB engine in
# app/db/session.py) -- not per-request. The Gemini client manages its
# own HTTP connection pooling internally.
_client = genai.Client(api_key=_settings.GEMINI_API_KEY)


def _build_prompt(
    *,
    diet_preference: DietPreference,
    daily_calories: int,
    daily_protein_g: int,
    daily_carbs_g: int,
    daily_fat_g: int,
) -> str:
    """
    Notice what this prompt does NOT ask the AI to decide: it does not
    ask for a calorie target, does not ask it to do any math -- those
    numbers were already computed deterministically in
    calorie_calculator.py and are handed in as FACTS the AI must design
    around. This is "constrain the AI to the part it's actually good
    at" applied directly -- see the module docstring for the reasoning.
    """
    return f"""
You are a certified nutrition and fitness coach. Design ONE WEEK
(7 days, day_number 1 through 7) of meals and workouts for a client
with these requirements:

- Dietary preference: {diet_preference.value} (every meal MUST respect this)
- Daily calorie target: {daily_calories} kcal
- Daily macro targets: {daily_protein_g}g protein, {daily_carbs_g}g carbs, {daily_fat_g}g fat

For EACH of the 7 days, provide:
- Exactly 4 meals: breakfast, lunch, dinner, and one snack, whose
  combined calories/macros land close to the daily targets above.
- 3 to 6 exercises appropriate for general fitness (mix of strength and
  cardio), with sets, reps, and rest_seconds.

Keep meal descriptions short (one sentence) and practical -- real food
a home cook can prepare, not restaurant-only dishes.
""".strip()


def _generate_weekly_plan_sync(
    *,
    diet_preference: DietPreference,
    daily_calories: int,
    daily_protein_g: int,
    daily_carbs_g: int,
    daily_fat_g: int,
) -> AIGeneratedPlan:
    prompt = _build_prompt(
        diet_preference=diet_preference,
        daily_calories=daily_calories,
        daily_protein_g=daily_protein_g,
        daily_carbs_g=daily_carbs_g,
        daily_fat_g=daily_fat_g,
    )

    response = _client.models.generate_content(
        model=_settings.GEMINI_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=AIGeneratedPlan,
            temperature=0.8,
        ),
    )

    # response.parsed is already a validated AIGeneratedPlan instance --
    # but we re-validate explicitly with model_validate as a defensive
    # habit: never trust a third-party SDK's "trust me" object without
    # your own validation boundary, even when it's usually right.
    return AIGeneratedPlan.model_validate(response.parsed)


async def generate_weekly_plan(
    *,
    diet_preference: DietPreference,
    daily_calories: int,
    daily_protein_g: int,
    daily_carbs_g: int,
    daily_fat_g: int,
) -> AIGeneratedPlan:
    """
    WHY asyncio.to_thread AROUND A "SYNC" AI CALL?
    -------------------------------------------------
    The Gemini SDK's `generate_content` is a blocking (synchronous)
    network call -- it doesn't `await` anything, it just blocks the
    thread until Google's servers respond (often several seconds for a
    creative generation like this one). If we called it directly inside
    an `async def`, it would freeze FastAPI's entire event loop for
    every other in-flight request for that whole duration -- exactly
    the mistake the async DB setup in Day 1 was designed to avoid.

    `asyncio.to_thread(...)` runs the blocking call in a separate worker
    thread and lets the event loop keep serving other requests while it
    waits. This is the standard fix whenever you must call a sync-only
    library (many AI SDKs, some image-processing libs) from async code.
    """
    return await asyncio.to_thread(
        _generate_weekly_plan_sync,
        diet_preference=diet_preference,
        daily_calories=daily_calories,
        daily_protein_g=daily_protein_g,
        daily_carbs_g=daily_carbs_g,
        daily_fat_g=daily_fat_g,
    )
