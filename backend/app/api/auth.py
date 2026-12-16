from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.schemas import AuthenticationResponse, LoginRequest, PublicUser, SignupRequest
from app.auth.security import DUMMY_HASH, hash_password, issue_access_token, verify_access_token, verify_password
from app.database.models import User
from app.database.session import get_db

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
Database = Annotated[Session, Depends(get_db)]
bearer = HTTPBearer(auto_error=False, bearerFormat="JWT")


def unauthorized():
    return HTTPException(401, "Invalid credentials", headers={"WWW-Authenticate": "Bearer"})


@router.post("/signup", status_code=201, response_model=PublicUser)
def signup(data: SignupRequest, db: Database):
    conflict = HTTPException(409, "Registration could not be completed with that email")
    if db.scalar(select(User.id).where(User.email == data.email)) is not None:
        raise conflict
    user = User(full_name=data.full_name, email=data.email,
                password_hash=hash_password(data.password.get_secret_value()))
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if getattr(getattr(exc.orig, "diag", None), "constraint_name", None) == "ix_users_email":
            raise conflict from None
        raise
    return user


@router.post("/login", response_model=AuthenticationResponse)
def login(data: LoginRequest, request: Request, response: Response, db: Database):
    request.app.state.login_limiter.check(request.client.host if request.client else "unknown")
    user = db.scalar(select(User).where(User.email == data.email))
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


def current_user(identity: Annotated[UUID, Depends(authenticated_id)], db: Database):
    user = db.get(User, identity)
    if user is None or not user.is_active:
        raise unauthorized()
    return user


@router.get("/me", response_model=PublicUser)
def me(user: Annotated[User, Depends(current_user)], response: Response):
    response.headers["Cache-Control"] = "no-store"
    return user
