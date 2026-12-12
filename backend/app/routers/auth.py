import logging

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm

from app.dependencies import DatabasePool, get_db_pool, get_storage_service
from app.schemas.auth import (
    ChangePasswordRequest,
    DeleteAccountRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.security import get_current_user
from app.services import auth_service
from app.services.storage_service import MinioStorageService

logger = logging.getLogger("rag.auth")

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"description": "Email is already registered"}},
)
def register(body: RegisterRequest, db_pool: DatabasePool = Depends(get_db_pool)):
    """Creates an account. Log in afterwards with POST /auth/login to get a token."""
    try:
        user = auth_service.create_user(db_pool, body.email, body.password)
    except auth_service.EmailAlreadyRegisteredError:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This email is already registered.")
    return UserResponse(id=user.id, email=user.email, created_at=user.created_at)


@router.post(
    "/login",
    response_model=TokenResponse,
    responses={401: {"description": "Wrong email or password"}},
)
def login(
    form: OAuth2PasswordRequestForm = Depends(),
    db_pool: DatabasePool = Depends(get_db_pool),
):
    """
    OAuth2 password flow, as in the FastAPI tutorial: form fields `username` (the email) and `password`,
    sent as application/x-www-form-urlencoded. This is also what the "Authorize" button in /docs uses.
    """
    user = auth_service.authenticate(db_pool, form.username, form.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return TokenResponse(
        access_token=auth_service.create_access_token(user.id),
        expires_in=auth_service.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.get("/me", response_model=UserResponse)
def me(user: auth_service.User = Depends(get_current_user)):
    """The logged-in user; the frontend can use it to check whether a saved token is still valid."""
    return UserResponse(id=user.id, email=user.email, created_at=user.created_at)


# A wrong current password answers 400, not 401: the frontend logs out on every 401
WRONG_PASSWORD = {400: {"description": "The current password is wrong"}}


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT, responses=WRONG_PASSWORD)
def change_password(
    body: ChangePasswordRequest,
    user: auth_service.User = Depends(get_current_user),
    db_pool: DatabasePool = Depends(get_db_pool),
):
    if not auth_service.check_password(db_pool, user.id, body.current_password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The current password is wrong.")
    auth_service.set_password(db_pool, user.id, body.new_password)


@router.post("/delete-account", status_code=status.HTTP_204_NO_CONTENT, responses=WRONG_PASSWORD)
def delete_account(
    body: DeleteAccountRequest,
    user: auth_service.User = Depends(get_current_user),
    db_pool: DatabasePool = Depends(get_db_pool),
    storage_service: MinioStorageService = Depends(get_storage_service),
):
    """Deletes the account with all its documents (including the stored files), chats and settings."""
    if not auth_service.check_password(db_pool, user.id, body.password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The password is wrong.")
    storage_keys = auth_service.delete_user(db_pool, user.id)
    # The database is the source of truth: the account is gone even if a file can't be removed
    for key in storage_keys:
        if not storage_service.delete_file(key):
            logger.warning("Account %s deleted, but its MinIO object %s was not removed", user.id, key)
