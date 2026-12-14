from datetime import datetime, timedelta, timezone

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from .config import JWT_EXPIRE_MINUTES, JWT_SECRET
from .db import get_db
from .errors import ApiError
from .models import User

pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")
bearer = HTTPBearer(auto_error=False)


def hash_password(p: str) -> str:
    return pwd.hash(p)


def verify_password(p: str, h: str) -> bool:
    return pwd.verify(p, h)


def create_token(user: User) -> str:
    payload = {"sub": str(user.id), "role": user.role,
               "exp": datetime.now(timezone.utc) + timedelta(minutes=JWT_EXPIRE_MINUTES)}
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer),
                 db: Session = Depends(get_db)) -> User:
    if creds is None:
        raise ApiError(401, "UNAUTHORIZED", "Missing or invalid authentication token.")
    try:
        data = jwt.decode(creds.credentials, JWT_SECRET, algorithms=["HS256"])
        user = db.get(User, int(data["sub"]))
    except (JWTError, KeyError, ValueError):
        raise ApiError(401, "UNAUTHORIZED", "Missing or invalid authentication token.")
    if user is None:
        raise ApiError(401, "UNAUTHORIZED", "Missing or invalid authentication token.")
    if user.is_blocked:
        raise ApiError(403, "ACCOUNT_BLOCKED", "This account is blocked.")
    return user


def admin_user(user: User = Depends(current_user)) -> User:
    # Role is read from the database on every request, not trusted from the browser.
    if user.role != "admin":
        raise ApiError(403, "FORBIDDEN", "Admins only.")
    return user
