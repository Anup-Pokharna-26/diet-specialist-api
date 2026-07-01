# The Complete Learning Guide — Diet Specialist API

Read this like a textbook chapter, not a reference you skim once. Every
section builds on the one before it. By the end you should be able to
explain this entire backend out loud, function by function, to an
interviewer — including WHY it's built this way, not just what it does.

---

## Table of Contents

1. [The Big Picture: What This App Actually Does](#1-the-big-picture)
2. [Project Structure — The Complete Map](#2-project-structure)
3. [FastAPI, Taught From Zero](#3-fastapi-taught-from-zero)
4. [SQLAlchemy + Postgres, Taught From Zero](#4-sqlalchemy--postgres-taught-from-zero)
5. [The AI Integration — Gemini](#5-the-ai-integration--gemini)
6. [Full Request Flow #1: Signing Up a User](#6-full-request-flow-1-signing-up-a-user)
7. [Full Request Flow #2: Generating a Diet + Workout Plan](#7-full-request-flow-2-generating-a-diet--workout-plan)
8. [Every File, Every Function — Reference](#8-every-file-every-function--reference)
9. [API Reference](#9-api-reference)
10. [Interview Cheat Sheet](#10-interview-cheat-sheet)

---

## 1. The Big Picture

This is a backend for an app that generates a personalized weekly diet
+ workout plan using AI. A user tells us their body stats (height,
weight, age, gender), lifestyle (job type, activity level), diet
preference (veg/non-veg/etc.), and a goal (lose/gain/maintain weight,
by how much, over how long). We:

1. **Compute** exact calorie and macro (protein/carb/fat) targets using
   real nutrition-science formulas (no AI involved — this is math).
2. **Ask Gemini** (Google's AI model) to design a creative week of
   meals and exercises that hit those exact numbers.
3. **Save** everything to Postgres.
4. **Serve** it back over HTTP (or print it in a console script).

The entire backend is built in **layers**, where each layer has exactly
one job and is only allowed to talk to the layer directly below it:

```
HTTP request
    ↓
app/api/          "what did the client ask for, in HTTP terms?"
    ↓
app/services/      "what's the business logic to fulfill that?"
    ↓
app/repositories/  "how do I read/write that in the database?"
    ↓
app/models/        "what does this data look like as a Postgres table?"
```

Plus two "sideways" layers used at every level:
- **app/schemas/** — defines what data looks like crossing a boundary
  (HTTP request/response bodies, and the AI's structured output).
- **app/core/** — cross-cutting infrastructure (settings, password
  hashing) that many layers depend on but that isn't business logic.

Why layer things this way? Because **the console script (`console.py`)
and the HTTP API (`app/api/`) are two completely different front doors
that call the EXACT SAME service functions.** Neither one contains any
business logic of its own — proof that the logic is properly isolated
and reusable. This is the single most important idea in this entire
codebase. Everything else is detail.

---

## 2. Project Structure

```
diet_specialist_app/
├── .env                        # your real secrets (gitignored, never commit)
├── .env.example                # template showing what .env needs, safe to commit
├── console.py                  # CLI entry point — talks to services directly
├── requirements.txt            # pinned Python dependencies
├── alembic.ini                 # Alembic (migrations) configuration
├── alembic/
│   ├── env.py                  # tells Alembic how to connect + what models exist
│   └── versions/                # one file per migration, in order, forming your schema's history
│
└── app/
    ├── main.py                  # FastAPI app creation + router wiring. NOTHING else.
    │
    ├── core/                    # cross-cutting infrastructure, not business logic
    │   ├── config.py              # typed Settings loaded once from .env
    │   └── security.py            # password hashing (bcrypt)
    │
    ├── db/                      # database plumbing (not your business data — the plumbing)
    │   ├── base_class.py          # the shared `Base` every model inherits from
    │   └── session.py             # async engine + `get_db()` FastAPI dependency
    │
    ├── models/                  # SQLAlchemy ORM models = shape of your Postgres tables
    │   ├── enums.py                # shared Python enums, mapped to native Postgres ENUM types
    │   ├── mixins.py               # TimestampMixin (created_at/updated_at), reused by every model
    │   ├── user.py                 # User table (auth identity only)
    │   ├── profile.py              # UserProfile table (1-to-1 with User: body/lifestyle data)
    │   ├── goal.py                 # Goal table (1-to-many with User: goals over time)
    │   ├── diet_plan.py            # DietPlan + Meal tables (header/line-item pattern)
    │   └── workout_plan.py         # WorkoutPlan + WorkoutExercise tables (same pattern)
    │
    ├── schemas/                  # Pydantic schemas = shape of data crossing a boundary
    │   ├── user.py                  # signup/onboarding request + user response shapes
    │   └── plan.py                  # AI's forced JSON output shape + plan response shapes
    │
    ├── repositories/             # the ONLY layer allowed to write SQLAlchemy queries
    │   ├── user_repository.py       # fetch/create User rows
    │   └── plan_repository.py       # fetch/create DietPlan/WorkoutPlan rows
    │
    ├── services/                 # business logic — orchestrates repositories + AI
    │   ├── calorie_calculator.py    # pure math: BMR → TDEE → calorie/macro targets
    │   ├── ai_client.py             # the ONLY file that imports the Gemini SDK
    │   ├── user_service.py          # onboarding orchestration
    │   └── plan_service.py          # THE main orchestrator: calc → AI → save
    │
    └── api/v1/                   # HTTP layer — thin wrappers around services
        ├── router.py                 # combines every endpoint router under one prefix
        └── endpoints/
            ├── users.py               # POST /users/onboard, GET /users/{id}
            └── plans.py               # POST/GET .../plans/...
```

### What each top-level folder is *for*, in one sentence each

| Folder | Answers the question... |
|---|---|
| `app/core/` | "What does every part of the app need to agree on?" (config, security) |
| `app/db/` | "How do I even talk to Postgres?" (connection plumbing, not data) |
| `app/models/` | "What does a row in this table look like in Python?" |
| `app/schemas/` | "What does this JSON payload look like coming in/out of the API?" |
| `app/repositories/` | "How do I fetch/save this specific thing in the database?" |
| `app/services/` | "What's the actual business rule/workflow here?" |
| `app/api/v1/` | "What HTTP verb+path+status code exposes this to the world?" |

### Why `models` and `schemas` are NOT the same classes (asked constantly in interviews)

A `User` **model** describes a Postgres row: it has `hashed_password`,
DB-managed timestamps, and SQLAlchemy relationship objects that only
work inside a live database session.

A `UserRead` **schema** describes what's safe to send over HTTP: no
password hash, ever. A `UserOnboardingRequest` schema describes what a
client is allowed to SEND you (plaintext `password`, which gets hashed
before it ever becomes part of a model). They diverge on purpose —
that divergence is the security boundary between "what's in the
database" and "what the internet is allowed to see."

---

## 3. FastAPI, Taught From Zero

### What FastAPI actually is

FastAPI is a Python web framework for building APIs. Three things make
it different from older frameworks (Flask/Django):

1. **It's built on `async`/`await` from the ground up** — it can handle
   many requests concurrently on a single process, as long as your code
   doesn't block the event loop with slow synchronous calls (this is
   WHY we use async SQLAlchemy + `asyncio.to_thread` for Gemini — see
   Section 5).
2. **It uses Python type hints as your validation layer.** You write
   `def onboard_user(request: UserOnboardingRequest)` and FastAPI
   automatically: parses the incoming JSON, validates every field
   against your Pydantic schema, and returns a clean 422 error to the
   client if anything's wrong — before your function body even runs.
3. **It generates interactive API documentation automatically** — from
   the same type hints, no extra work. That's `/docs` (Swagger UI) and
   `/openapi.json` you used in Postman.

### The request lifecycle, concretely, using our own code

Take `app/api/v1/endpoints/users.py`:

```python
@router.post("/onboard", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def onboard_user(
    request: UserOnboardingRequest, db: AsyncSession = Depends(get_db)
) -> UserRead:
```

When a `POST /api/v1/users/onboard` request arrives:

1. FastAPI reads the JSON body and tries to build a
   `UserOnboardingRequest` out of it (defined in `app/schemas/user.py`).
   If a required field is missing or the wrong type, FastAPI returns a
   `422 Unprocessable Entity` automatically — your function is never
   even called.
2. FastAPI sees `db: AsyncSession = Depends(get_db)` and runs
   `get_db()` (from `app/db/session.py`) to obtain a database session,
   then hands it to your function as the `db` argument. This is called
   **dependency injection** — see the dedicated explanation below.
3. Your function body runs, calls the service layer, and returns a
   `User` ORM object.
4. Because the route declares `response_model=UserRead`, FastAPI takes
   whatever you returned and re-shapes/validates it against `UserRead`
   before serializing to JSON. This is also a SECURITY feature: even if
   your function accidentally returned something containing
   `hashed_password`, `response_model` strips any field not declared on
   `UserRead`. The response model is a filter, not just documentation.
5. `status_code=status.HTTP_201_CREATED` sets the HTTP status. Without
   it, FastAPI defaults every success response to `200 OK` — fine much
   of the time, but wrong for "I just created a resource."

### Dependency Injection (`Depends`) — the concept interviewers probe hardest

`Depends(get_db)` doesn't call `get_db` for you ahead of time. FastAPI
inspects the function signature, sees it needs a `get_db` result, and
calls it FOR EACH INCOMING REQUEST, at request time. Look at
`app/db/session.py`:

```python
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
```

Because this is a generator (`yield`, not `return`), FastAPI treats it
specially: everything before `yield` runs BEFORE your route handler,
and everything after `yield` runs AFTER your route handler finishes —
success or exception, because it's wrapped in `try/finally`. This
guarantees a session is opened once per request and ALWAYS closed,
even if your code raises halfway through. You get automatic resource
cleanup without writing a single `try/finally` yourself in every route.

The other superpower of DI: **testability.** In a test, you can
override `get_db` to hand back a fake/test database session, and every
route that depends on it transparently gets the fake one — without
changing a single line of route code.

### Why every route function is `async def`

If a route is `async def`, FastAPI can run OTHER requests' code while
this one is waiting on I/O (a DB query, an HTTP call to Gemini) — as
long as that waiting is done via `await` on something that's ALSO
async. This is the entire reason we use `asyncpg` + async SQLAlchemy
(Section 4) and why the Gemini call gets wrapped in `asyncio.to_thread`
(Section 5) — a blocking call inside an `async def` would freeze the
whole server for every other user during that wait, defeating the
entire point of using FastAPI.

### `APIRouter` and why routes are split across files

`app/api/v1/endpoints/users.py` and `plans.py` each create their own
`APIRouter()` instance and define routes on it. `app/api/v1/router.py`
then collects them:

```python
api_router = APIRouter()
api_router.include_router(users.router)
api_router.include_router(plans.router)
```

And `app/main.py` mounts that ONE combined router under a version
prefix:

```python
app.include_router(api_router, prefix="/api/v1")
```

This is why every path in Section 9 starts with `/api/v1` even though
no individual route file mentions that prefix — it's applied once, in
one place, at the top. Add a new feature area (say, `auth.py`) later
and `main.py` never needs to change again; you just add one more
`include_router` line in `router.py`.

---

## 4. SQLAlchemy + Postgres, Taught From Zero

### What an ORM is, and why we use one

SQLAlchemy is an **ORM** (Object-Relational Mapper): it lets you
represent database tables as Python classes and rows as Python objects,
so you write `user.email` instead of hand-writing
`SELECT email FROM users WHERE id = ...` everywhere. You still CAN drop
to raw SQL when needed — but for 95% of CRUD work, the ORM is faster to
write and much harder to get wrong (e.g., it automatically escapes
values, preventing SQL injection).

### The 2.0-style "Mapped" syntax we use everywhere

Look at any model, e.g. `app/models/user.py`:

```python
class User(Base, TimestampMixin):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
```

- `Mapped[int]` / `Mapped[str]` is a **type hint** telling both Python
  AND SQLAlchemy what type this column is in Python.
- `mapped_column(...)` is where you configure the actual DATABASE
  column: its SQL type, constraints (`nullable`, `unique`), indexes.

This is SQLAlchemy 2.0's modern style — older tutorials use
`Column(Integer, primary_key=True)` without type hints. The 2.0 style
gives you real editor autocomplete and static type-checking, which is
worth knowing is a relatively recent (2023+) improvement if an
interviewer asks about SQLAlchemy versions.

### `Base` — why every model inherits from it (`app/db/base_class.py`)

```python
class Base(DeclarativeBase):
    pass
```

`Base` is SQLAlchemy's internal registry: every class that inherits
from it gets tracked in `Base.metadata`. Alembic later reads
`Base.metadata` to know "these are ALL the tables that should exist,"
and compares that against what's actually in Postgres to generate
migrations. If a model class exists but is never imported anywhere,
`Base.metadata` doesn't know about it — this is exactly why
`app/models/__init__.py` imports every single model file, and why
`alembic/env.py` does `import app.models` before running.

### Why ASYNC SQLAlchemy specifically (`asyncpg` + `create_async_engine`)

Regular (sync) SQLAlchemy with `psycopg2` BLOCKS the entire Python
process on every database call. In a sync web server, that's usually
fine because each request often gets its own OS thread. But FastAPI's
whole model is a SINGLE event loop juggling many requests
concurrently — a blocking DB call would freeze EVERY other in-flight
request for its duration. `asyncpg` is a Postgres driver built for
`async`/`await`; async SQLAlchemy (`AsyncSession`, `create_async_engine`)
sits on top of it so a slow query only blocks the ONE request waiting
on it, not the whole server.

Look at `app/db/session.py`:

```python
engine = create_async_engine(settings.DATABASE_URL, echo=settings.DEBUG, pool_pre_ping=True)
AsyncSessionLocal = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
```

- `engine` manages a POOL of real TCP connections to Postgres — it's
  created once, at import time, and reused for the app's whole life.
- `AsyncSessionLocal` is a FACTORY. Each call to it produces a new
  `Session` object representing one "conversation" with the database —
  in our app, that's one per HTTP request (via `get_db()`) or one per
  `console.py` run.
- `expire_on_commit=False` — explained in depth below, because it's the
  source of the single trickiest bug we hit building this project.

### The `MissingGreenlet` bug — the most important async-ORM lesson in this whole project

Early on, this code crashed:

```python
await db.commit()
await db.refresh(user)      # <-- this line
print(user.profile.current_weight_kg)   # <-- crashes here
```

Error: `sqlalchemy.exc.MissingGreenlet: greenlet_spawn has not been
called; can't call await_only() here.`

**What happened**: `db.refresh(user)` marks the object's attributes as
"stale, reload from DB on next access" — including relationships like
`.profile` that were ALREADY loaded in memory. The next time you touch
`user.profile`, SQLAlchemy tries to silently run a new query to reload
it — a **lazy load**. In SYNC SQLAlchemy this "just works" (blocking,
invisibly). In ASYNC SQLAlchemy, a lazy load requires an `await`, and
Python has no way to sneak an implicit `await` into a plain attribute
access (`obj.attr`) — hence the crash.

**The fix, two parts**:
1. Configure `AsyncSessionLocal` with `expire_on_commit=False` — after
   `commit()`, don't automatically expire the object's attributes.
   Anything already loaded in Python (columns AND relationships you
   explicitly attached) stays usable without a new query.
2. Whenever you fetch data and know you'll need a relationship,
   eager-load it UP FRONT as part of the original query, using
   `selectinload`:

```python
stmt = select(User).options(selectinload(User.profile), selectinload(User.goals)).where(...)
```

This is why every repository function that returns a `User`
(`app/repositories/user_repository.py`) always eager-loads `.profile`
and `.goals` in the same query — never relying on lazy-loading. **Know
this bug and its fix cold — it's one of the most common real-world
async-SQLAlchemy interview/debugging scenarios.**

### Relationships and cascades — how tables reference each other

```python
# app/models/user.py
profile: Mapped["UserProfile | None"] = relationship(
    back_populates="user", uselist=False, cascade="all, delete-orphan"
)
```

- `relationship(...)` is a PYTHON-side convenience — it does NOT create
  a database column. It tells SQLAlchemy "when I access `user.profile`,
  go find the matching row via the foreign key on the OTHER table."
  The real foreign key column (`user_profiles.user_id`) lives on
  `UserProfile`, defined in `app/models/profile.py`.
- `back_populates="user"` links this relationship to the matching
  `relationship()` on the other side (`UserProfile.user`), so setting
  one side automatically keeps the other consistent in memory.
- `cascade="all, delete-orphan"` is PYTHON/ORM-level: delete a `User`
  in a session and SQLAlchemy will also delete its profile/goals/plans.
- **Separately**, the database itself ALSO enforces this via
  `ForeignKey("users.id", ondelete="CASCADE")` in `app/models/profile.py`
  — a DATABASE-level guarantee that survives even raw SQL deletes that
  don't go through the ORM at all. We deliberately have BOTH: the ORM
  cascade for convenience in Python, the DB constraint as the real
  source of truth. We proved this works in Day 2 testing: deleting a
  `User` row via `db.delete()` automatically wiped its `UserProfile`
  and `Goal` rows too.
- `ondelete="SET NULL"` (used for `DietPlan.goal_id`) means something
  different: deleting a `Goal` does NOT delete the diet plans that
  reference it — it just nulls out the reference. A plan's history
  should survive even if its originating goal is later removed.

### Native Postgres ENUM types (`app/models/enums.py`)

```python
class Gender(str, enum.Enum):
    MALE = "male"
    FEMALE = "female"
    OTHER = "other"
```

```python
gender: Mapped[Gender] = mapped_column(Enum(Gender, name="gender_enum"), nullable=False)
```

Two layers of safety here: Python's `Enum` gives you autocomplete and
catches typos before code even runs. `sqlalchemy.Enum` then maps this
to a REAL Postgres `ENUM` type (`CREATE TYPE gender_enum AS ENUM (...)`)
— so even a raw SQL `INSERT` that bypasses Python entirely gets
rejected by Postgres if it tries to insert `'martian'` into a `gender`
column. Validation exists at BOTH the application layer and the
database layer — never rely on just one.

### `Numeric` vs `Float` for physical measurements

```python
height_cm: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
```

`Float` (Postgres `double precision`) is binary floating point and can
introduce tiny rounding errors. `Numeric(5, 2)` stores EXACT decimal
values (up to 5 total digits, 2 after the decimal point). Same
reasoning as "never use float for money" — applied here to weight/height
because precision matters for calorie math downstream.

### JSONB — structured columns AND flexible columns on the same table

```python
# app/models/diet_plan.py
ai_raw_response: Mapped[dict] = mapped_column(JSONB, nullable=True)
```

`DietPlan` has STRICT, structured columns for anything we filter/sort/
compute on (`daily_calorie_target`, dates) — but ALSO one `JSONB`
column storing Gemini's full raw response. `JSONB` (binary JSON,
Postgres-specific — not the same as generic `JSON`) is stored in a
parsed format that's both compact and directly queryable (you could
later write `WHERE ai_raw_response->>'notes' = ...`). This
"structured-columns-plus-JSONB-escape-hatch" pattern is a real,
common senior-level schema design choice: strict where you need to
query, flexible where you need to store more than today's schema
anticipated.

### Alembic — migrations, and what `env.py` actually does

Alembic is version control FOR YOUR DATABASE SCHEMA, the same way git
is version control for code. Each file in `alembic/versions/` is one
migration: a Python file with `upgrade()` (apply this change) and
`downgrade()` (undo it), auto-generated by comparing your SQLAlchemy
models against the live database.

`alembic/env.py` is the wiring that makes `alembic revision
--autogenerate` and `alembic upgrade head` actually work:

```python
from app.core.config import get_settings
from app.db.base_class import Base
import app.models   # <-- forces every model to register on Base.metadata

settings = get_settings()
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)
target_metadata = Base.metadata
```

- Pulling `DATABASE_URL` from OUR `Settings` (not hardcoding it in
  `alembic.ini`) means dev/staging/prod each use their own `.env` with
  zero Alembic changes.
- `target_metadata = Base.metadata` is what lets `--autogenerate` DIFF
  "what my Python models say" against "what Postgres actually has" and
  write the migration FOR you.
- The `import app.models` line is not decorative — without it,
  `Base.metadata` would be empty and Alembic would think you have zero
  tables, generating a migration that DROPS everything.

Commands you'll actually use:
```bash
alembic revision --autogenerate -m "description of the change"   # generate a migration
alembic upgrade head                                               # apply all pending migrations
alembic current                                                    # what's applied right now
alembic history                                                    # full migration history
```

---

## 5. The AI Integration — Gemini

### The library: `google-genai`

We use Google's official `google-genai` Python SDK (`pip install
google-genai`) to call the Gemini API. Import and client creation live
in EXACTLY ONE file: `app/services/ai_client.py`.

```python
from google import genai
from google.genai import types

_client = genai.Client(api_key=_settings.GEMINI_API_KEY)
```

**Why isolate the SDK to one file?** Same reasoning as repositories
isolating SQL. If Gemini's API changes (it already did — we had to
upgrade `google-genai` from `0.3.0` to `1.75.0` mid-project because the
old version couldn't validate nested Pydantic schemas), or if you ever
swap providers entirely (OpenAI, Claude, a local model), you change ONE
file. Every caller (`plan_service.py`) just calls
`ai_client.generate_weekly_plan(...)` and has no idea which vendor is
behind it.

### Structured output: forcing the AI to return exactly the shape you want

This is the single most important AI-integration technique in this
project. Instead of prompting "please reply in JSON" and hoping,
we pass a real Pydantic class as `response_schema`:

```python
# app/schemas/plan.py
class AIGeneratedPlan(BaseModel):
    meals: list[MealOut]
    exercises: list[ExerciseOut]
```

```python
# app/services/ai_client.py
response = _client.models.generate_content(
    model=_settings.GEMINI_MODEL,
    contents=prompt,
    config=types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=AIGeneratedPlan,
        temperature=0.8,
    ),
)
plan = AIGeneratedPlan.model_validate(response.parsed)
```

`response_mime_type="application/json"` + `response_schema=...`
constrains Gemini's TOKEN GENERATION itself so the output is guaranteed
to be valid JSON matching that exact shape — required fields present,
correct types, enum values restricted to what you declared. `response.
parsed` hands back an already-validated instance of that class. We then
call `model_validate` again ourselves anyway — a defensive habit: never
fully trust a third-party SDK's "trust me" object without your own
validation boundary.

Compare this to naive prompt-based JSON: a malformed AI reply becomes a
`ValidationError` you catch in ONE place, instead of a silent bug three
layers downstream when some code assumes a field exists that the AI
happened to omit that one time.

### `temperature=0.8` — what it controls

Temperature controls RANDOMNESS in the AI's output. `0` = almost
deterministic (same prompt → nearly same answer every time). Higher
values (we use `0.8`) = more creative/varied output. We want variety in
meal/exercise suggestions between different plan generations, so a
moderately high temperature is appropriate here — but we'd use a LOW
temperature for something like "classify this text," where you want
consistency, not creativity.

### Why calorie math is NOT delegated to the AI

`app/services/calorie_calculator.py` computes `daily_calorie_target`
and macros using the Mifflin-St Jeor formula — pure Python arithmetic,
zero AI involved. The prompt then hands Gemini these as FIXED FACTS to
design around:

```python
f"Daily calorie target: {daily_calories} kcal
Daily macro targets: {daily_protein_g}g protein, {daily_carbs_g}g carbs, {daily_fat_g}g fat"
```

**Golden rule for any AI-integrated app**: if a deterministic formula
can compute something exactly, compute it in code. Only hand the AI the
part that's genuinely generative (creative meal ideas, exercise
variety) — never ask an LLM to do arithmetic you could do yourself; it
will occasionally get it subtly wrong, and there's no reason to accept
that risk for a solved problem.

### Running a blocking SDK call inside an async app: `asyncio.to_thread`

`generate_content(...)` is a SYNCHRONOUS (blocking) network call — it
doesn't `await` anything internally, it just blocks the calling thread
until Google's servers respond (often several seconds). Calling it
directly inside an `async def` would freeze FastAPI's entire event loop
for every other in-flight request. The fix, in `ai_client.py`:

```python
async def generate_weekly_plan(...) -> AIGeneratedPlan:
    return await asyncio.to_thread(_generate_weekly_plan_sync, ...)
```

`asyncio.to_thread` runs the blocking function in a separate worker
thread, letting the event loop keep serving other requests while it
waits. This is the standard fix any time you must call a sync-only
library (many AI SDKs, image processing, etc.) from async code.

### The prompt itself — what we actually ask for

See `_build_prompt` in `ai_client.py`: it asks for exactly 7 days, 4
meals/day (breakfast/lunch/dinner/snack), 3-6 exercises/day, explicitly
states the diet preference ("every meal MUST respect this"), and gives
the exact calorie/macro numbers to hit. Being this specific in a prompt
— explicit counts, explicit constraints, explicit numbers — is the
practical skill called **prompt engineering**: vague prompts get vague,
inconsistent results; specific, structured prompts (especially combined
with `response_schema`) get consistent, usable ones.

---

## 6. Full Request Flow #1: Signing Up a User

Trace `POST /api/v1/users/onboard` from HTTP all the way to Postgres
and back. This is the flow to be able to draw on a whiteboard.

```
1. Client sends POST /api/v1/users/onboard with JSON body
        ↓
2. FastAPI parses + validates body against UserOnboardingRequest
   (app/schemas/user.py) — invalid data never reaches your code
        ↓
3. FastAPI resolves Depends(get_db) → runs get_db() (app/db/session.py)
   → opens a new AsyncSession for this request
        ↓
4. app/api/v1/endpoints/users.py: onboard_user() route function runs
        ↓
5. Calls user_service.onboard_user(db, request, today=date.today())
   (app/services/user_service.py)
        │
        ├─ 5a. user_repository.get_by_email(db, request.email)
        │       → SELECT ... WHERE email = ? (with profile/goals eager-loaded)
        │       → if found: raise EmailAlreadyRegisteredError
        │
        ├─ 5b. hash_password(request.password)  (app/core/security.py)
        │       → bcrypt.hashpw(...) — never store the plaintext
        │
        ├─ 5c. Build a User object in Python, with .profile and .goals
        │       attached (NOT saved yet — just Python objects in memory)
        │
        └─ 5d. user_repository.create(db, user)
                → db.add(user); await db.commit()
                → ONE transaction: INSERT INTO users, user_profiles, goals
        ↓
6. Route function wraps the returned User in UserRead.model_validate(user)
   → strips hashed_password, shapes the response
        ↓
7. FastAPI serializes UserRead to JSON, sets status 201, sends response
        ↓
8. get_db()'s `finally: await session.close()` runs — session cleaned up
```

If step 5a finds an existing email, the exception propagates up to the
route function, which catches it and raises `HTTPException(409, ...)` —
FastAPI converts that into a proper HTTP 409 response with a JSON error
body. Nothing below the route layer knows or cares about HTTP status
codes — that translation happens in exactly one place.

---

## 7. Full Request Flow #2: Generating a Diet + Workout Plan

`POST /api/v1/users/{user_id}/plans/generate` — the flow that touches
every layer, including the AI.

```
1. Client sends POST /api/v1/users/5/plans/generate
        ↓
2. app/api/v1/endpoints/plans.py: generate_plan() route runs
        │
        ├─ 2a. _get_user_or_404(user_id, db)
        │       → user_repository.get_by_id() — 404 if missing
        │
        └─ 2b. plan_service.generate_weekly_plans(db, user, today=...)
                (app/services/plan_service.py — THE orchestrator)
                │
                ├─ Find the user's active Goal (in-memory, from user.goals
                │  already eager-loaded) — raise NoActiveGoalError if none
                │
                ├─ calorie_calculator.calculate_daily_targets(...)
                │  → pure math: BMR (Mifflin-St Jeor) → TDEE → goal-adjusted
                │    calorie target → 30/40/30 macro split
                │  → returns CalorieTargets(daily_calories, protein_g, ...)
                │
                ├─ ai_client.generate_weekly_plan(diet_preference, targets...)
                │  → asyncio.to_thread wraps the blocking Gemini call
                │  → builds a prompt with the exact numbers + diet preference
                │  → Gemini returns JSON matching AIGeneratedPlan exactly
                │  → returns a validated AIGeneratedPlan (meals + exercises)
                │
                ├─ Assemble real ORM objects: a DietPlan with a list of
                │  Meal children, a WorkoutPlan with a list of
                │  WorkoutExercise children — built from the AI's structured
                │  output, using the CALCULATED (not AI-guessed) calorie/macro
                │  numbers as the DietPlan's own columns
                │
                └─ plan_repository.create_diet_plan(db, diet_plan)
                   plan_repository.create_workout_plan(db, workout_plan)
                   → db.add(...) + commit() — cascades insert all Meal/
                     WorkoutExercise children automatically in one transaction
        ↓
3. Route wraps both returned objects into GeneratedPlanResponse
   (DietPlanRead + WorkoutPlanRead, both from app/schemas/plan.py)
        ↓
4. FastAPI serializes to JSON, status 201, sends response
```

Notice: the ONLY network call to a third party in this entire flow is
inside `ai_client.py`. Everything else is deterministic Python and
Postgres. If Gemini is down, you get a clean exception at ONE point in
the stack, not a mystery failure somewhere in your database logic.

---

## 8. Every File, Every Function — Reference

### `app/core/config.py`
- **`Settings`** (class) — typed representation of every environment
  variable the app needs. Pydantic validates types at startup; a
  missing/malformed `.env` value crashes the app immediately with a
  clear error, instead of failing mysteriously deep in some request.
- **`get_settings()`** — `@lru_cache`'d factory. Called instead of a
  bare module-level `settings = Settings()` so FastAPI's `Depends()`
  system COULD override it in tests later; `@lru_cache` means the
  `.env` file is parsed exactly once no matter how many times you call
  this function.

### `app/core/security.py`
- **`hash_password(plain_password)`** — bcrypt-hashes a plaintext
  password (truncated to bcrypt's 72-byte limit) for storage.
- **`verify_password(plain_password, hashed_password)`** — checks a
  login attempt's plaintext password against a stored hash, without
  ever needing to "decrypt" anything (hashing is one-way by design).

### `app/db/base_class.py`
- **`Base`** — the empty `DeclarativeBase` subclass every model
  inherits from; SQLAlchemy uses it internally to track all your models
  for `Base.metadata` (which Alembic reads).

### `app/db/session.py`
- **`engine`** — the async connection pool to Postgres, created once.
- **`AsyncSessionLocal`** — factory producing a new `AsyncSession` per
  call (one per HTTP request, via `get_db`).
- **`get_db()`** — FastAPI dependency; yields a session, guarantees
  `session.close()` runs after the request regardless of success/failure.

### `app/models/enums.py`
Every fixed-choice field in the app, as a Python `str, Enum` (serializes
cleanly to JSON) mapped to a native Postgres `ENUM` type: `Gender`,
`ActivityLevel`, `WorkType`, `DietPreference`, `GoalType`, `GoalStatus`,
`MealType`, `PlanStatus`.

### `app/models/mixins.py`
- **`TimestampMixin`** — adds `created_at`/`updated_at` to any model
  that inherits it, with `server_default=func.now()` (Postgres itself
  fills the value in, a single source of truth across app servers) and
  `onupdate=func.now()` (auto-refreshes `updated_at` on every UPDATE).

### `app/models/user.py`
- **`User`** — auth identity only: `email`, `hashed_password`,
  `full_name`, `is_active`. Relationships to `profile` (1-to-1),
  `goals`/`diet_plans`/`workout_plans` (1-to-many), all with
  `cascade="all, delete-orphan"`.

### `app/models/profile.py`
- **`UserProfile`** — body + lifestyle data, 1-to-1 with `User`
  (enforced via `unique=True` on the `user_id` foreign key). Holds
  `date_of_birth`, `gender`, `height_cm`, `current_weight_kg`,
  `activity_level`, `work_type`, `diet_preference`.

### `app/models/goal.py`
- **`Goal`** — 1-to-many with `User`: a user can have many goals over
  time, one `ACTIVE` at a time (via the `status` column), preserving
  history instead of overwriting.

### `app/models/diet_plan.py`
- **`DietPlan`** — one week's calorie/macro targets + metadata
  (header). Holds `ai_raw_response` (JSONB, the full unprocessed
  Gemini output).
- **`Meal`** — one meal on one day of a `DietPlan` (line item).

### `app/models/workout_plan.py`
- **`WorkoutPlan`** / **`WorkoutExercise`** — identical header/line-item
  shape to diet_plan.py, for workouts instead of meals.

### `app/schemas/user.py`
- **`ProfileCreate`**, **`GoalCreate`** — the body/lifestyle and goal
  portions of a signup request.
- **`UserOnboardingRequest`** — the full signup payload: email,
  password, full_name, profile, goal — everything `POST
  /users/onboard` accepts.
- **`ProfileRead`**, **`GoalRead`**, **`UserRead`** — response shapes,
  built with `ConfigDict(from_attributes=True)` so they can be built
  directly from ORM objects (`UserRead.model_validate(user)`).

### `app/schemas/plan.py`
- **`MealOut`**, **`ExerciseOut`** — one meal / one exercise, exactly
  as the AI must return them.
- **`AIGeneratedPlan`** — the full shape forced onto Gemini via
  `response_schema`: a week of meals + exercises.
- **`MealRead`**, **`ExerciseRead`**, **`DietPlanRead`**,
  **`WorkoutPlanRead`**, **`GeneratedPlanResponse`** — API response
  shapes, built from the saved ORM objects.

### `app/repositories/user_repository.py`
- **`get_by_email(db, email)`** / **`get_by_id(db, user_id)`** — fetch
  a `User`, always eager-loading `.profile` and `.goals` via
  `selectinload` (never rely on lazy-loading in async code).
- **`create(db, user)`** — persists an already-built `User` object
  graph (with `.profile`/`.goals` attached in Python) in one
  transaction. Deliberately does NOT call `db.refresh()` afterward —
  see Section 4's `MissingGreenlet` explanation for why.

### `app/repositories/plan_repository.py`
- **`create_diet_plan` / `create_workout_plan`** — persist an
  already-built plan object graph (parent + all children) in one
  `add()` + `commit()`, relying on cascade to insert children.
- **`get_active_diet_plan` / `get_active_workout_plan`** — fetch the
  most recently generated `ACTIVE`-status plan for a user, eager-loading
  its meals/exercises.

### `app/services/calorie_calculator.py`
- **`calculate_bmr(gender, weight_kg, height_cm, age_years)`** — the
  Mifflin-St Jeor formula, sex-specific constant included.
- **`calculate_daily_targets(...)`** — BMR → TDEE (× activity
  multiplier) → goal-adjusted calorie target (±deficit/surplus based on
  target weight change ÷ timeframe, using ~7700 kcal per kg of body
  fat) → clamped to a safe minimum (1200 kcal) → 30/40/30 macro split
  in grams. Returns a `CalorieTargets` dataclass. Zero AI involved —
  see Section 5's "why not delegate math to the AI" explanation.

### `app/services/ai_client.py`
- **`_build_prompt(...)`** — constructs the exact prompt text sent to
  Gemini, embedding the CALCULATED calorie/macro numbers as fixed
  requirements, not something the AI decides.
- **`_generate_weekly_plan_sync(...)`** — the actual (blocking) call to
  `client.models.generate_content(...)` with `response_schema=
  AIGeneratedPlan`.
- **`generate_weekly_plan(...)`** (async) — wraps the sync call in
  `asyncio.to_thread` so it can't block FastAPI's event loop.

### `app/services/user_service.py`
- **`onboard_user(db, request, today)`** — checks for an existing
  email, hashes the password, builds the `User`+`UserProfile`+`Goal`
  object graph (computing `end_date` from `today + duration_weeks`),
  and persists it via the repository. This is the ONE place signup
  business logic lives — both `console.py` and the HTTP route call it.

### `app/services/plan_service.py`
- **`generate_weekly_plans(db, user, today)`** — THE main orchestrator.
  Validates the user has a profile + active goal, calls the calorie
  calculator, calls the AI client, assembles ORM objects from the AI's
  structured response, and saves both plans via the repository. See
  Section 7 for the full step-by-step trace.

### `app/api/v1/router.py`
- **`api_router`** — combines every feature router (`users`, `plans`)
  under one object that `main.py` mounts with the `/api/v1` prefix,
  once.

### `app/api/v1/endpoints/users.py`
- **`onboard_user`** route — `POST /users/onboard`, calls
  `user_service.onboard_user`, translates `EmailAlreadyRegisteredError`
  into HTTP 409.
- **`get_user`** route — `GET /users/{user_id}`, translates a missing
  user into HTTP 404.

### `app/api/v1/endpoints/plans.py`
- **`_get_user_or_404`** — shared helper, not a route itself.
- **`generate_plan`** route — `POST /users/{id}/plans/generate`, calls
  `plan_service.generate_weekly_plans`, translates
  `ProfileIncompleteError`/`NoActiveGoalError` into HTTP 400.
- **`get_active_diet_plan`** / **`get_active_workout_plan`** routes —
  `GET` endpoints, translate "no plan yet" into HTTP 404.

### `console.py`
The CLI front door. `collect_onboarding_input()` gathers answers via
`input()` and builds a `UserOnboardingRequest` — the exact same schema
the HTTP route uses. `main()` then calls `user_service.onboard_user`
and `plan_service.generate_weekly_plans` — the SAME service functions
the HTTP routes call — proving the business logic is genuinely
interface-agnostic.

---

## 9. API Reference

Base URL: `http://127.0.0.1:8000/api/v1`

### `POST /users/onboard`
Creates a user + profile + first goal in one call.

**Request body** (`UserOnboardingRequest`):
```json
{
  "email": "jane@example.com",
  "password": "at-least-8-chars",
  "full_name": "Jane Doe",
  "profile": {
    "date_of_birth": "1995-03-10",
    "gender": "female",
    "height_cm": 165,
    "current_weight_kg": 70,
    "activity_level": "light",
    "work_type": "desk_job",
    "diet_preference": "vegetarian"
  },
  "goal": {
    "goal_type": "lose_weight",
    "target_weight_kg": 62,
    "duration_weeks": 10
  }
}
```
**Responses**: `201` (`UserRead`) · `409` if the email is already
registered · `422` if the body fails schema validation.

### `GET /users/{user_id}`
Fetch a user with profile + goals. `200` (`UserRead`) · `404` if unknown.

### `POST /users/{user_id}/plans/generate`
Computes calorie/macro targets, calls Gemini, saves + returns both
plans. `201` (`GeneratedPlanResponse`) · `404` unknown user · `400` if
the user has no profile or no active goal.

### `GET /users/{user_id}/plans/diet`
Fetch the user's active diet plan. `200` (`DietPlanRead`) · `404` if
none exists yet.

### `GET /users/{user_id}/plans/workout`
Fetch the user's active workout plan. `200` (`WorkoutPlanRead`) · `404`
if none exists yet.

---

## 10. Interview Cheat Sheet

Be able to answer every one of these, in your own words, without notes:

1. **Why does `get_settings()` use `@lru_cache`?** Parse `.env` once,
   share the same Settings object everywhere, enable test overrides via
   FastAPI's `Depends` system.
2. **Why is the DB session a `yield` dependency instead of `return`?**
   Guarantees cleanup (`session.close()`) after every request, success
   or failure — Python's `try/finally` built into FastAPI's DI.
3. **Why async SQLAlchemy + asyncpg instead of sync + psycopg2?** A
   blocking DB call would freeze FastAPI's entire event loop for every
   other concurrent request.
4. **What causes `MissingGreenlet`, and how do you avoid it?** Touching
   an expired/unloaded relationship outside an `await`-aware context
   (e.g., after `db.refresh()`). Fix: eager-load with `selectinload` up
   front; avoid unnecessary `refresh()` calls when `expire_on_commit=
   False` already keeps your objects usable.
5. **Why separate `models` from `schemas`?** Models = storage shape
   (can contain secrets, DB-only fields). Schemas = wire shape (must
   never leak secrets, has its own validation rules).
6. **Why do repositories exist as their own layer?** All SQL in one
   place: swap the query implementation, add caching, or unit-test
   services with a fake repository — without touching business logic.
7. **Why is `Goal` its own table instead of columns on `UserProfile`?**
   A value that changes over time, where history matters, becomes a
   child table + status column — never an overwritten column.
8. **Why `Numeric` instead of `Float` for weight/height?** Exact
   decimal representation; `Float` risks binary rounding error.
9. **Why native Postgres `Enum` types instead of plain strings?**
   Database-level rejection of invalid values — validation isn't only
   in application code.
10. **Why JSONB for `ai_raw_response` alongside structured columns on
    the same table?** Structured columns for what you filter/sort/
    query; JSONB for flexible data you might need later without forcing
    a rigid schema today.
11. **`ondelete="CASCADE"` vs `ondelete="SET NULL"`?** CASCADE when the
    child is meaningless without the parent (profile without a user).
    SET NULL when the child should outlive the parent reference (a diet
    plan should survive its goal being deleted).
12. **Why does calorie math happen in Python, not via the AI prompt?**
    LLMs aren't calculators — never delegate something you can compute
    exactly and deterministically; reserve the AI for genuinely
    generative work.
13. **What does `response_schema` do in the Gemini SDK, and why prefer
    it over "reply in JSON" prompting?** Constrains token generation so
    the reply is guaranteed to match your Pydantic schema — turns
    malformed-AI-output into a single caught `ValidationError` instead
    of a silent downstream bug.
14. **Why wrap the Gemini call in `asyncio.to_thread`?** It's a
    blocking SDK call; running it directly inside `async def` would
    freeze the event loop for every other request during the wait.
15. **Why are the API route functions so thin?** All business logic
    lives in `app/services/`, reused identically by `console.py` and
    the HTTP layer — the routes only translate HTTP ⇄ service calls and
    map exceptions to status codes.
16. **What's the real security gap in the current API?** `user_id` is
    just a URL path parameter — anyone can pass any ID and act as that
    user. Fixed in Day 6 with JWT auth: the authenticated user's
    identity comes from a verified token, not a client-supplied value.
