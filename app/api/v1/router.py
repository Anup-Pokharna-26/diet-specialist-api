"""
app/api/v1/router.py

WHY A SEPARATE "combine all routers" FILE INSTEAD OF WIRING EVERYTHING
DIRECTLY IN main.py?
--------------------------------------------------------------------------
As the API grows past a handful of endpoints, main.py should NOT need
to change every time you add a new feature area (users, plans, later:
auth, admin, etc.). Each feature gets its own router file in
app/api/v1/endpoints/; this file just collects them all under one
`api_router` with a shared `/api/v1` version prefix; main.py includes
THAT one router, once.

WHY VERSION THE API AT ALL (`/api/v1/...`)?
-----------------------------------------------
Once real clients (a mobile app, a frontend) depend on your API shape,
you can't freely change field names or behavior without breaking them.
Versioning the URL (`v1`, later `v2`) lets you introduce breaking
changes in a NEW version while old clients keep working against the
old one. Baking this in from day one, even with just one version, is a
cheap insurance policy real APIs almost always need eventually.
"""

from fastapi import APIRouter

from app.api.v1.endpoints import plans, users

api_router = APIRouter()
api_router.include_router(users.router)
api_router.include_router(plans.router)
