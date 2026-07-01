"""
app/api/v1/endpoints/users.py

WHY IS THIS FILE SO THIN?
----------------------------
Compare this to app/services/user_service.py. Almost none of the actual
logic lives here -- this file's ONLY jobs are:

1. Declare the HTTP shape (method, path, status code, request/response
   schema) -- the stuff that's specific to "this is a web API".
2. Get a DB session via `Depends(get_db)`.
3. Call the service function.
4. Translate service-layer exceptions into HTTP status codes.

That's it. No SQL, no password hashing, no business rules -- all of
that already exists in app/services/user_service.py and was already
proven to work by console.py. This route is a THIN WRAPPER around code
that already works, which is exactly the point of the layered
architecture: the console script and this HTTP route are two different
"front doors" to the identical business logic.
"""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.repositories import user_repository
from app.schemas.user import UserOnboardingRequest, UserRead
from app.services import user_service

router = APIRouter(prefix="/users", tags=["users"])


@router.post("/onboard", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def onboard_user(
    request: UserOnboardingRequest, db: AsyncSession = Depends(get_db)
) -> UserRead:
    """
    Signs up a new user AND records their body profile + first goal in
    one call -- mirrors exactly what console.py's onboarding flow does,
    because it calls the same `user_service.onboard_user` function.

    WHY status_code=201, NOT THE DEFAULT 200?
    --------------------------------------------
    HTTP has a real convention here: 200 OK means "here's some data",
    201 Created specifically means "I created a new resource as a
    result of this request." A POST that creates a user should return
    201, not 200 -- interviewers notice when candidates get status
    codes right, because it signals you've actually read the HTTP spec
    instead of copy-pasting.
    """
    try:
        user = await user_service.onboard_user(db, request, today=date.today())
    except user_service.EmailAlreadyRegisteredError as exc:
        # 409 Conflict: the request is well-formed, but it conflicts
        # with existing state (this email already has an account).
        # This is the correct status code for "duplicate resource" --
        # not 400 (which means "your request itself was malformed").
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return UserRead.model_validate(user)


@router.get("/{user_id}", response_model=UserRead)
async def get_user(user_id: int, db: AsyncSession = Depends(get_db)) -> UserRead:
    user = await user_repository.get_by_id(db, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return UserRead.model_validate(user)
