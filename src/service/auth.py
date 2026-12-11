"""JWT authentication, RBAC and invitation tokens."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from passlib.context import CryptContext

from src.storage.models import get_db_session, UserModel

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer()
SECRET_KEY = "chatbot-creator-secret-key-change-in-production"
ALGORITHM = "HS256"
TOKEN_EXPIRE_HOURS = 24
INVITE_EXPIRE_DAYS = 7


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(hours=TOKEN_EXPIRE_HOURS)
    to_encode.update({"exp": expire, "kind": "access"})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def create_invite_token(email: str, workspace_id: str, role: str) -> str:
    expire = datetime.utcnow() + timedelta(days=INVITE_EXPIRE_DAYS)
    return jwt.encode(
        {"email": email, "workspace_id": workspace_id, "role": role,
         "exp": expire, "kind": "invite"},
        SECRET_KEY,
        algorithm=ALGORITHM,
    )


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")


def decode_invite_token(token: str) -> dict:
    payload = decode_token(token)
    if payload.get("kind") != "invite" or not payload.get("email"):
        raise HTTPException(400, "Invalid invitation token")
    return payload


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> UserModel:
    payload = decode_token(credentials.credentials)
    if payload.get("kind") != "access":
        raise HTTPException(401, "Invalid token type")
    user_id = payload.get("user_id")
    if not user_id:
        raise HTTPException(401, "Invalid token payload")

    session = next(get_db_session())
    try:
        user = session.query(UserModel).filter_by(id=user_id).first()
        if not user:
            raise HTTPException(401, "User not found")
        return user
    finally:
        session.close()


def get_current_user_optional(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(
        HTTPBearer(auto_error=False)
    ),
) -> Optional[UserModel]:
    if not credentials:
        return None
    try:
        return get_current_user(credentials)
    except HTTPException:
        return None


def require_role(*roles: str):
    """Require one of the given roles."""
    def checker(user: UserModel = Depends(get_current_user)) -> UserModel:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return user
    return checker


# Common dependency factories
require_manager = require_role("owner", "admin")
require_owner = require_role("owner")
require_any = require_role("owner", "admin", "member")
