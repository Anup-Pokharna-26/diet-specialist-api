# Diet Specialist API — Day 1-4 (full backend, console-driven)

An AI-powered diet & workout plan generator. Backend: **FastAPI + PostgreSQL
(async SQLAlchemy 2.0 + Alembic) + Gemini**. Frontend (React Native) comes
much later — right now we're mastering the backend.

## Why the project is laid out this way

```
diet_specialist_app/
├── app/
│   ├── main.py            # FastAPI entrypoint. ONLY wiring, no logic.
│   ├── core/
│   │   └── config.py       # Typed settings, loaded once from .env
│   ├── db/
│   │   ├── base_class.py   # Shared declarative Base for all models
│   │   └── session.py      # Async engine + get_db() dependency
│   ├── models/             # SQLAlchemy ORM models (Day 2 — DONE)
│   │   ├── enums.py          # Gender, ActivityLevel, WorkType, DietPreference, GoalType, MealType, PlanStatus
│   │   ├── mixins.py          # TimestampMixin (created_at/updated_at, DRY across models)
│   │   ├── user.py            # User (auth identity only)
│   │   ├── profile.py         # UserProfile (1-to-1 with User: body + lifestyle data)
│   │   ├── goal.py            # Goal (1-to-many: a user's goals over time)
│   │   ├── diet_plan.py       # DietPlan + Meal (header/line-items pattern)
│   │   └── workout_plan.py    # WorkoutPlan + WorkoutExercise (same pattern)
│   ├── schemas/             # Pydantic request/response schemas (Day 3 — DONE)
│   │   ├── user.py            # onboarding request + read schemas
│   │   └── plan.py            # AI response_schema + plan read schemas
│   ├── repositories/        # Raw DB queries, isolated from business logic (Day 3 — DONE)
│   │   ├── user_repository.py
│   │   └── plan_repository.py
│   ├── services/            # Business logic: talks to repositories + Gemini (Day 3-4 — DONE)
│   │   ├── calorie_calculator.py  # pure BMR/TDEE/macro math, no AI
│   │   ├── ai_client.py           # the ONLY file that imports google.genai
│   │   ├── user_service.py        # onboarding orchestration
│   │   └── plan_service.py        # the main orchestrator: calc -> AI -> save
│   └── api/v1/               # Route definitions (Day 5 — not started; console.py is
│                              # the interface for now, calling the same services)
├── alembic/                 # Database migration scripts (version control for your schema)
├── requirements.txt
└── .env.example
```

This is a **layered architecture** — the single most common pattern in
real backend jobs, and the #1 thing interviewers probe with "walk me
through your project." Each layer has ONE job:

- **api/** — receives HTTP requests, validates input shape, calls a service. No SQL here, ever.
- **services/** — the business rules ("can this user generate a new plan today?", "call Gemini, then save the result"). No raw SQL here either.
- **repositories/** — the ONLY layer allowed to write SQLAlchemy queries. If you ever need to switch databases or mock the DB in tests, you only touch this layer.
- **models/** — how your data is shaped in PostgreSQL.
- **schemas/** — how your data is shaped over the API (these are NOT the same thing — a very common interview question is "why do you have both models and schemas?").

Why does this matter for an interview? Because it proves you understand
**separation of concerns** — the difference between someone who can make
an endpoint "work" and someone who can maintain a codebase 50 endpoints
later without it collapsing.

## Setup (run this on your own machine, not here)

1. **Create your database** (you already have PostgreSQL installed):
   ```bash
   createdb diet_specialist
   ```

2. **Create a virtual environment and install dependencies:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate        # on Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. **Configure your environment:**
   ```bash
   cp .env.example .env
   ```
   Then edit `.env`:
   - Set `DATABASE_URL` to match your local Postgres user/password/db name.
   - Set `GEMINI_API_KEY` to your real key from https://aistudio.google.com/apikey
   - Set `SECRET_KEY` to any long random string (we'll use it Day 6).

4. **Run the server:**
   ```bash
   uvicorn app.main:app --reload
   ```

5. **Verify it's alive:**
   Open http://127.0.0.1:8000/health — you should see:
   ```json
   {"status": "ok", "app": "Diet Specialist API", "environment": "development"}
   ```
   Also open http://127.0.0.1:8000/docs — FastAPI auto-generates a full
   interactive API explorer from your code. This is one of FastAPI's
   biggest selling points versus Flask/Django — mention it in your interview.

6. **Confirm Alembic is wired correctly** (no migrations exist yet — that's Day 2):
   ```bash
   alembic history
   ```
   No errors = your `.env` → `Settings` → Alembic wiring works end to end.

## What you should be able to explain after Day 1 (interview drill)

- Why does `get_settings()` use `@lru_cache`?
- Why is the DB session a generator (`yield`) instead of `return`?
- Why do we use `asyncpg` + async SQLAlchemy instead of plain `psycopg2`?
- What does Alembic actually do, and why does `env.py` need `target_metadata`?
- Why is business logic never allowed directly in `app/api/`?

If you can answer all five in your own words, Day 1 is mastered.

## Day 2 — Database schema (done)

Tables created (see `app/models/`) and applied to the real local Postgres
database via `alembic upgrade head`:

- `users` — auth identity only (email, hashed_password, full_name, is_active)
- `user_profiles` — 1-to-1 with users: date_of_birth, gender, height_cm,
  current_weight_kg, activity_level, work_type, diet_preference
- `goals` — 1-to-many with users: goal_type, target_weight_kg,
  duration_weeks, start_date/end_date, status (history-preserving, never
  overwritten in place)
- `diet_plans` + `meals` — header/line-item pattern (like an Order +
  OrderItems). `diet_plans.ai_raw_response` is a Postgres `JSONB` column
  storing the full raw Gemini response, alongside structured columns
  (daily_calorie_target, macros) used for querying/filtering.
- `workout_plans` + `workout_exercises` — same header/line-item shape.

Key design decisions worth being able to explain out loud:

1. **Why is body/lifestyle data a separate `user_profiles` table instead
   of columns on `users`?** Keeps the auth table (read on every request)
   small; profile data is optional/filled in later (onboarding flow);
   enforced as strictly 1-to-1 via a `UNIQUE` constraint on the foreign
   key, not just a plain foreign key.
2. **Why is `goals` its own table instead of columns on the profile?**
   A user's goal changes over time (lose weight, then later build
   muscle) — model "a value that changes over time but where history
   matters" as a child table with a `status` column, never by
   overwriting a column in place.
3. **Why `Numeric` instead of `Float` for weight/height?** `Float` is
   binary floating point and can introduce rounding error. `Numeric(5,2)`
   stores exact decimal values — the same reasoning as "never use float
   for money."
4. **Why native Postgres `Enum` types instead of plain strings?** The
   database itself rejects invalid values (e.g. inserting
   `gender = 'martian'` fails at the DB layer), not just in application
   code.
5. **Why JSONB for `ai_raw_response` but real columns for calories/macros?**
   Structured columns for whatever you filter/sort/query on; JSONB for
   flexible "everything else" data you might need later but don't want
   to force into rigid columns yet. Both column types on the *same
   table*, deliberately.
6. **Why `ondelete="CASCADE"` vs `ondelete="SET NULL"`?** Deleting a
   `User` cascades to delete their profile/goals/plans (nothing orphaned
   makes sense without the user). Deleting a `Goal` only nulls out
   `diet_plans.goal_id` / `workout_plans.goal_id` — a plan's dietary
   history should survive even if the goal that spawned it is later
   removed.

**A real async-SQLAlchemy gotcha we hit and fixed while testing this**:
calling `await db.refresh(user)` and then touching `user.profile`
raised `sqlalchemy.exc.MissingGreenlet`. Reason: `refresh()` expires the
object's attributes, and accessing an expired relationship triggers a
**lazy load** — an implicit query — which async SQLAlchemy cannot run
outside of an explicit `await`. The fix: eager-load relationships you
need with `selectinload()` as part of the original query, e.g.
`select(User).options(selectinload(User.profile), selectinload(User.goals))`.
This is a very real, very common async-ORM interview trap — know it cold.

Verify Day 2 yourself:
```bash
alembic current      # should show the Day 2 revision as applied
alembic history       # should show the Day 2 migration
```

## Day 3 — Schemas + Repositories (done)

- `app/schemas/user.py` — `UserOnboardingRequest` (signup + profile + goal
  in one payload for the console flow), plus `*Read` schemas with
  `model_config = ConfigDict(from_attributes=True)` for converting ORM
  objects to API-shaped output.
- `app/schemas/plan.py` — `AIGeneratedPlan` is the key schema: it's
  reused as BOTH the Gemini `response_schema` (forcing the AI's JSON
  reply into this exact shape) AND, conceptually, an API response shape.
  One Pydantic class, two jobs — see its docstring for why that's a
  deliberate design choice.
- `app/repositories/user_repository.py` + `plan_repository.py` — every
  `select(...)` / `session.add(...)` in the whole app lives in these two
  files. Notice `get_by_email`/`get_by_id` always eager-load relationships
  with `selectinload(...)` up front (the Day 2 `MissingGreenlet` lesson
  applied consistently).

## Day 4 — Services: calorie math + Gemini integration (done)

- `app/services/calorie_calculator.py` — **pure, deterministic** BMR
  (Mifflin-St Jeor formula) → TDEE → goal-adjusted calorie target →
  30/40/30 protein/carb/fat macro split. No AI, no randomness. Read the
  module docstring: the core lesson is **never let an LLM compute
  something you can compute exactly** — use it only for the creative
  part.
- `app/services/ai_client.py` — the ONLY file in the entire app that
  imports `google.genai`. Uses Gemini's structured-output mode
  (`response_mime_type="application/json"` + `response_schema=AIGeneratedPlan`)
  so the AI's reply is guaranteed to match our Pydantic schema — no
  fragile "please reply in JSON" prompt-begging. The sync Gemini SDK
  call is wrapped in `asyncio.to_thread(...)` so it can't block FastAPI's
  event loop later.
- `app/services/user_service.py` / `plan_service.py` — orchestration
  only. `plan_service.generate_weekly_plans` is the star: fetch goal +
  profile → compute targets → call AI → assemble ORM objects → save.
  Trace it top to bottom; it's the whole app's business logic in ~60
  lines, and it doesn't contain a single raw SQL statement or a direct
  call to the Gemini SDK — it only calls the layers that do.

### Two real bugs we hit and fixed while building this (know these cold)

1. **`passlib` is broken with modern `bcrypt`.** `passlib[bcrypt]==1.7.4`
   (the textbook FastAPI-tutorial choice) hasn't been updated since 2020
   and crashes against `bcrypt>=4.1` (`AttributeError: module 'bcrypt'
   has no attribute '__about__'`). Fix: `app/core/security.py` calls the
   actively-maintained `bcrypt` package directly instead of going through
   the unmaintained wrapper. **Lesson**: a "standard" tutorial dependency
   can silently rot; always verify your stack actually runs, don't just
   trust that a pinned version still works.
2. **`google-genai==0.3.0` couldn't validate nested Pydantic schemas**
   as a `response_schema` (`pydantic_core.ValidationError` on `$ref` /
   `$defs`). Upgraded to `1.75.0`, which handles nested models correctly.
   **Lesson**: fast-moving AI SDKs break in ways core web frameworks
   rarely do — pin them, but expect to bump the pin more often.

### Console app — the interface for now (`console.py`, project root)

Run it directly — no HTTP server needed:
```bash
venv\Scripts\python.exe console.py
```
It asks onboarding questions with `input()`, then calls the EXACT SAME
`user_service`/`plan_service` functions a future FastAPI route will
call. This proves the whole stack (Postgres + async SQLAlchemy + Gemini)
end-to-end before any HTTP/auth complexity gets added. Confirmed working:
a real user, profile, and goal inserted into Postgres; a real Gemini
call returning a validated 7-day plan (28 meals, 30-40 exercises); all
of it persisted with correct foreign keys and read back successfully.

**A known simplification**: cardio/duration-based exercises (e.g.
"Brisk Walking") are shoehorned into the same `sets`/`reps` columns as
strength exercises (e.g. `1 set x 20 reps` really means "20 minutes").
A more precise schema would add a `duration_seconds` column as an
alternative to `sets`/`reps` — a good exercise for you to try yourself
once you're comfortable writing a new Alembic migration.

## Day 5 — FastAPI HTTP routes (done)

`app/api/v1/endpoints/users.py` and `plans.py` are deliberately THIN --
almost no logic lives in them. Each route: gets a DB session via
`Depends(get_db)`, calls a service function (the exact same ones
`console.py` calls), and translates service-layer exceptions into HTTP
status codes. This proves the layered architecture's payoff: the
console script and the HTTP API are two different "front doors" onto
identical business logic, with zero duplicated logic between them.

Endpoints (all under `/api/v1`, wired via `app/api/v1/router.py`):

| Method | Path                              | Purpose                                   |
|--------|-----------------------------------|--------------------------------------------|
| POST   | `/users/onboard`                  | Sign up + profile + first goal, one call   |
| GET    | `/users/{user_id}`                | Fetch a user with profile + goals          |
| POST   | `/users/{user_id}/plans/generate` | Calls Gemini, saves + returns both plans   |
| GET    | `/users/{user_id}/plans/diet`     | Fetch the active diet plan                 |
| GET    | `/users/{user_id}/plans/workout`  | Fetch the active workout plan              |

Status codes used on purpose (know why for the interview):
- **201** on both POST endpoints — they create a new resource, not just
  return data (200 would be the wrong signal to a client).
- **409 Conflict** when onboarding an email that's already registered —
  the request is well-formed but conflicts with existing state (not
  400, which means the request itself was malformed).
- **404 Not Found** for an unknown `user_id` or a user with no active
  plan yet.
- **400 Bad Request** if you try to generate a plan for a user with no
  profile or no active goal yet.

### Run the server and test it yourself (e.g. with Postman)

```bash
venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Then either:
- Open **http://127.0.0.1:8000/docs** — FastAPI's auto-generated Swagger
  UI. You can execute every endpoint above directly from the browser,
  no Postman needed, and see real request/response schemas.
- Or import **http://127.0.0.1:8000/openapi.json** into Postman
  (Postman -> Import -> paste that URL) to auto-generate a full
  collection with all 5 endpoints already configured.

Confirmed working live during Day 5 build: onboarding a real user,
hitting the duplicate-email 409, fetching a 404 for both a missing user
and a missing plan, and a full `POST /plans/generate` call that hit
Gemini and returned a real vegetarian 7-day plan honoring both the
calorie target and the diet preference.

Next: **Day 6 — JWT auth** (login endpoint, `python-jose`-issued bearer
tokens, and protecting these routes so `user_id` comes from the token
instead of the URL path — a real security issue in the current version:
right now anyone can pass ANY `user_id` and read/generate plans for a
user that isn't them).
