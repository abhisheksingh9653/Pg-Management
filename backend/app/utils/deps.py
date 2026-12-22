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
    Authenticate and return the current PG Owner / Admin from JWT token.
    Explicitly rejects tenant tokens to prevent role confusion / privilege escalation.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None:
        raise credentials_exception

    payload = decode_access_token(credentials.credentials)
    if payload is None:
        raise credentials_exception

    # Block tenant tokens from accessing owner/admin endpoints
    if payload.get("role") == "tenant":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Owner access required.",
        )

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
    Authenticate and return the current tenant/resident from JWT token.
    Requires explicit role == 'tenant'.
    """
    from app.models.customer import Customer

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate resident credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None:
        raise credentials_exception

    payload = decode_access_token(credentials.credentials)
    if payload is None or payload.get("role") != "tenant":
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
