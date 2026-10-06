from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.utils.security import decode_access_token

security_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
    db: Session = Depends(get_db),
) -> User:
    """
    Dependency to authenticate and return the current user from JWT token.
    Raises 401 Unauthorized if token is missing, invalid, or expired.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None:
        raise credentials_exception

    token = credentials.credentials
    payload = decode_access_token(token)
    if payload is None:
        raise credentials_exception

    user_id_str: Optional[str] = payload.get("sub")
    if user_id_str is None:
        raise credentials_exception

    try:
        user_id = int(user_id_str)
    except (ValueError, TypeError):
        raise credentials_exception

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise credentials_exception

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user account",
        )

    return user


def get_current_tenant(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
    db: Session = Depends(get_db),
):
    """
    Dependency to authenticate and return the current resident/tenant from JWT token.
    Raises 401 Unauthorized if token is missing, invalid, expired, or not a tenant role.
    """
    from app.models.customer import Customer

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate resident credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None:
        raise credentials_exception

    token = credentials.credentials
    payload = decode_access_token(token)
    if payload is None:
        raise credentials_exception

    if payload.get("role") != "tenant":
        raise credentials_exception

    tenant_id_str: Optional[str] = payload.get("sub")
    if tenant_id_str is None:
        raise credentials_exception

    try:
        tenant_id = int(tenant_id_str)
    except (ValueError, TypeError):
        raise credentials_exception

    tenant = db.query(Customer).filter(Customer.id == tenant_id).first()
    if tenant is None:
        raise credentials_exception

    if tenant.status not in ("active", "vacated"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Resident record is inactive or closed.",
        )

    return tenant

