import json
from typing import Iterable, Optional
from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
import jwt

from app.core.security import (
    ROLE_ANALYST,
    ROLE_MANAGER,
    ROLE_ORG_ADMIN,
    ROLE_SUPER_ADMIN,
    ROLE_VIEWER,
    decode_token,
    hash_api_key,
)
from app.database.session import get_db
from app.models.operations import ApiKey, AuditLog
from app.models.user import User

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = decode_token(credentials.credentials)
        if payload.get("type") != "access":
            raise HTTPException(status_code=401, detail="Invalid token type")
        user_id = int(payload.get("sub"))
    except (jwt.PyJWTError, ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    if user.status != "active":
        raise HTTPException(status_code=403, detail="User account is inactive")
    return user


def require_roles(allowed_roles: Iterable[str]):
    allowed = set(allowed_roles)

    def _checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{current_user.role}' does not have permission for this action",
            )
        return current_user

    return _checker


def get_effective_org_id(
    current_user: User,
    requested_org_id: Optional[int] = None,
) -> int:
    """Enforce strict organization-level data isolation unless Super Admin explicitly targets an org."""
    if requested_org_id is not None and requested_org_id != current_user.organization_id:
        if current_user.role != ROLE_SUPER_ADMIN:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cross-organization data access is forbidden",
            )
        return requested_org_id
    return current_user.organization_id


def verify_api_key_header(
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    db: Session = Depends(get_db),
) -> int:
    """Authenticate external integration requests using X-API-Key and return organization_id."""
    if not x_api_key:
        raise HTTPException(status_code=401, detail="Missing X-API-Key header")
    hashed = hash_api_key(x_api_key)
    key_obj = (
        db.query(ApiKey)
        .filter(ApiKey.key_hash == hashed, ApiKey.is_active.is_(True))
        .first()
    )
    if not key_obj:
        raise HTTPException(status_code=401, detail="Invalid or revoked API key")
    from datetime import datetime, timezone
    key_obj.last_used_at = datetime.now(timezone.utc)
    db.commit()
    return key_obj.organization_id


def write_audit_log(
    db: Session,
    organization_id: int,
    user_id: Optional[int],
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    details: Optional[dict] = None,
    request: Optional[Request] = None,
) -> None:
    ip = request.client.host if (request and request.client) else None
    entry = AuditLog(
        organization_id=organization_id,
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        details_json=json.dumps(details or {}),
        ip_address=ip,
    )
    db.add(entry)
    db.commit()


WRITE_ROLES = {ROLE_SUPER_ADMIN, ROLE_ORG_ADMIN, ROLE_MANAGER, ROLE_ANALYST}
ADMIN_ROLES = {ROLE_SUPER_ADMIN, ROLE_ORG_ADMIN}
READ_ROLES = {ROLE_SUPER_ADMIN, ROLE_ORG_ADMIN, ROLE_MANAGER, ROLE_ANALYST, ROLE_VIEWER}
