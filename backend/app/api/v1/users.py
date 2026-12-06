from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import (
    ADMIN_ROLES,
    get_current_user,
    get_effective_org_id,
    require_roles,
    write_audit_log,
)
from app.core.security import ALL_ROLES, ROLE_SUPER_ADMIN, hash_password
from app.database.session import get_db
from app.models.operations import AuditLog
from app.models.organization import Organization
from app.models.user import User
from app.schemas import OrganizationOut, OrganizationUpdate, UserCreate, UserOut, UserUpdate

router = APIRouter(tags=["Users & Organizations"])


def _to_user_out(user: User, org_map: dict[int, str]) -> UserOut:
    return UserOut(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        organization_id=user.organization_id,
        organization_name=org_map.get(user.organization_id),
        role=user.role,
        status=user.status,
        created_at=user.created_at,
        last_login=user.last_login,
    )


@router.get("/users", response_model=List[UserOut])
def list_users(
    organization_id: Optional[int] = Query(None),
    current_user: User = Depends(require_roles(ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    if current_user.role == ROLE_SUPER_ADMIN and organization_id is None:
        users = db.query(User).order_by(User.created_at.desc()).all()
    else:
        eff_org = get_effective_org_id(current_user, organization_id)
        users = (
            db.query(User)
            .filter(User.organization_id == eff_org)
            .order_by(User.created_at.desc())
            .all()
        )
    orgs = db.query(Organization).all()
    org_map = {o.id: o.name for o in orgs}
    return [_to_user_out(u, org_map) for u in users]


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    request: Request,
    current_user: User = Depends(require_roles(ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    if payload.role not in ALL_ROLES:
        raise HTTPException(status_code=400, detail=f"Invalid role. Allowed: {ALL_ROLES}")
    if payload.role == ROLE_SUPER_ADMIN and current_user.role != ROLE_SUPER_ADMIN:
        raise HTTPException(status_code=403, detail="Only Super Admin can assign Super Admin role")

    target_org_id = get_effective_org_id(current_user, payload.organization_id)
    if db.query(User).filter(User.email == payload.email.lower().strip()).first():
        raise HTTPException(status_code=400, detail="Email already exists")

    user = User(
        full_name=payload.full_name.strip(),
        email=payload.email.lower().strip(),
        password_hash=hash_password(payload.password),
        organization_id=target_org_id,
        role=payload.role,
        status="active",
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    write_audit_log(
        db,
        organization_id=target_org_id,
        user_id=current_user.id,
        action="user.created",
        resource_type="user",
        resource_id=str(user.id),
        details={"email": user.email, "role": user.role},
        request=request,
    )
    org = db.query(Organization).filter(Organization.id == user.organization_id).first()
    return _to_user_out(user, {user.organization_id: org.name if org else ""})


@router.put("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    payload: UserUpdate,
    request: Request,
    current_user: User = Depends(require_roles(ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    get_effective_org_id(current_user, user.organization_id)

    if payload.role is not None:
        if payload.role not in ALL_ROLES:
            raise HTTPException(status_code=400, detail="Invalid role")
        if payload.role == ROLE_SUPER_ADMIN and current_user.role != ROLE_SUPER_ADMIN:
            raise HTTPException(status_code=403, detail="Only Super Admin can promote to Super Admin")
        user.role = payload.role
    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    if payload.status is not None:
        if payload.status not in {"active", "inactive", "suspended"}:
            raise HTTPException(status_code=400, detail="Invalid user status")
        user.status = payload.status

    db.commit()
    db.refresh(user)

    write_audit_log(
        db,
        organization_id=user.organization_id,
        user_id=current_user.id,
        action="user.updated",
        resource_type="user",
        resource_id=str(user.id),
        details={"role": user.role, "status": user.status},
        request=request,
    )
    org = db.query(Organization).filter(Organization.id == user.organization_id).first()
    return _to_user_out(user, {user.organization_id: org.name if org else ""})


@router.delete("/users/{user_id}")
def delete_user(
    user_id: int,
    request: Request,
    current_user: User = Depends(require_roles(ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="You cannot delete your own account")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    get_effective_org_id(current_user, user.organization_id)

    org_id = user.organization_id
    db.delete(user)
    db.commit()
    write_audit_log(
        db,
        organization_id=org_id,
        user_id=current_user.id,
        action="user.deleted",
        resource_type="user",
        resource_id=str(user_id),
        request=request,
    )
    return {"message": "User deleted"}


@router.get("/organizations", response_model=List[OrganizationOut])
def list_organizations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role == ROLE_SUPER_ADMIN:
        return db.query(Organization).order_by(Organization.id.asc()).all()
    return db.query(Organization).filter(Organization.id == current_user.organization_id).all()


@router.get("/organizations/current", response_model=OrganizationOut)
def get_current_organization(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    org = db.query(Organization).filter(Organization.id == current_user.organization_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    return org


@router.put("/organizations/current", response_model=OrganizationOut)
def update_current_organization(
    payload: OrganizationUpdate,
    request: Request,
    current_user: User = Depends(require_roles(ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    org = db.query(Organization).filter(Organization.id == current_user.organization_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    if payload.name is not None:
        org.name = payload.name.strip()
    if payload.industry is not None:
        org.industry = payload.industry.strip()
    if payload.plan is not None and current_user.role == ROLE_SUPER_ADMIN:
        org.plan = payload.plan.strip()
    if payload.settings_json is not None:
        org.settings_json = payload.settings_json
    db.commit()
    db.refresh(org)

    write_audit_log(
        db,
        organization_id=org.id,
        user_id=current_user.id,
        action="organization.updated",
        resource_type="organization",
        resource_id=str(org.id),
        request=request,
    )
    return org


@router.get("/audit-logs")
def list_audit_logs(
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(require_roles(ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.organization_id == current_user.organization_id)
        .order_by(AuditLog.created_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": l.id,
            "user_id": l.user_id,
            "action": l.action,
            "resource_type": l.resource_type,
            "resource_id": l.resource_id,
            "details_json": l.details_json,
            "ip_address": l.ip_address,
            "created_at": l.created_at,
        }
        for l in logs
    ]
