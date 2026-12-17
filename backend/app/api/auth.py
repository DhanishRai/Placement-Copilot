from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pymongo.errors import DuplicateKeyError

from app.auth.schemas import AuthenticationResponse, LoginRequest, PublicUser, SignupRequest
from app.auth.security import DUMMY_HASH, hash_password, issue_access_token, verify_access_token, verify_password
from app.database.models import User
from app.database.session import get_users
from app.database.users import UserRepository

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
Users = Annotated[UserRepository, Depends(get_users)]
bearer = HTTPBearer(auto_error=False, bearerFormat="JWT")


def unauthorized():
    return HTTPException(401, "Invalid credentials", headers={"WWW-Authenticate": "Bearer"})


@router.post("/signup", status_code=201, response_model=PublicUser)
def signup(data: SignupRequest, users: Users):
    try:
        return users.create_user(data.full_name, data.email, hash_password(data.password.get_secret_value()))
    except DuplicateKeyError:
        raise HTTPException(409, "Registration could not be completed with that email") from None


@router.post("/login", response_model=AuthenticationResponse)
def login(data: LoginRequest, request: Request, response: Response, users: Users):
    request.app.state.login_limiter.check(request.client.host if request.client else "unknown")
    user = users.get_user_by_email(data.email)
    valid = verify_password(data.password.get_secret_value(), user.password_hash if user else DUMMY_HASH)
    if not valid or user is None or not user.is_active:
        raise unauthorized()
    token, seconds = issue_access_token(user.id)
    response.headers["Cache-Control"] = "no-store"
    return AuthenticationResponse(access_token=token, expires_in=seconds)


def authenticated_id(credential: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> UUID:
    if credential is None:
        raise unauthorized()
    try:
        return verify_access_token(credential.credentials)
    except ValueError:
        raise unauthorized() from None


def current_user(identity: Annotated[UUID, Depends(authenticated_id)], users: Users):
    user = users.get_user_by_id(identity)
    if user is None or not user.is_active:
        raise unauthorized()
    return user


@router.get("/me", response_model=PublicUser)
def me(user: Annotated[User, Depends(current_user)], response: Response):
    response.headers["Cache-Control"] = "no-store"
    return user
