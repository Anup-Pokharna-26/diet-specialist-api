"""
app/db/session.py

WHY ASYNC?
----------
FastAPI's whole selling point is handling many concurrent requests
efficiently. If you use a SYNC database driver (like plain psycopg2),
every DB call BLOCKS the entire event loop -- one slow query freezes
your whole server for every other user. That defeats the purpose of
using FastAPI at all.

So we use:
  - asyncpg          -> the actual async PostgreSQL driver
  - SQLAlchemy 2.0's async engine -> the ORM layer on top of it

THE THREE THINGS THIS FILE SETS UP:
1. `engine`            -> manages the actual pool of DB connections
2. `AsyncSessionLocal` -> a factory that produces new "conversations"
                          with the database (a Session)
3. `get_db()`          -> a FastAPI dependency you'll `Depends()` on inside
                          every route that needs the database
"""

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings

settings = get_settings()

# `echo=settings.DEBUG` -> when True, SQLAlchemy prints every SQL statement
# it runs to the console. INVALUABLE while learning: you SEE the real SQL
# your Python code generates. Turn it off in production (too noisy/slow).
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    pool_pre_ping=True,  # checks a connection is alive before using it
)

# A "sessionmaker" is a factory. Every time you call AsyncSessionLocal(),
# you get a brand new Session object representing one unit of work
# (e.g. "everything that happens during one API request").
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,  # keeps objects usable after commit (see note below)
    autoflush=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI Dependency: yields a database session per request.

    WHY A GENERATOR (yield) INSTEAD OF return?
    -------------------------------------------
    FastAPI dependencies that use `yield` get special treatment: whatever
    code is AFTER the yield runs automatically once the request is done
    (success OR failure). This is how we guarantee the session is always
    closed -- even if your route raises an exception halfway through.
    It's Python's version of a try/finally, built into FastAPI's DI system.

    HOW YOU'LL USE THIS (you'll see this constantly starting Day 3):

        @router.get("/users/{id}")
        async def get_user(id: int, db: AsyncSession = Depends(get_db)):
            ...

    FastAPI sees `Depends(get_db)`, runs this generator, hands your route
    the session object, and cleans up afterward automatically.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
