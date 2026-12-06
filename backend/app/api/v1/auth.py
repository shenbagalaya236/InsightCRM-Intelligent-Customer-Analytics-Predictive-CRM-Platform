import re
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, write_audit_log
from app.core.security import (
    ROLE_ORG_ADMIN,
    create_access_token,
    create_password_reset_token,
    hash_password,
    verify_password,
    verify_password_reset_token,
)
from app.database.session import get_db
from app.models.organization import Organization
from app.models.user import User
from app.schemas import (
    ForgotPasswordRequest,
    ProfileUpdate,
    ResetPasswordRequest,
    TokenResponse,
    UserLogin,
    UserOut,
    UserRegister,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "organization"


def _serialize_user(user: User, db: Session) -> UserOut:
    org = db.query(Organization).filter(Organization.id == user.organization_id).first()
    return UserOut(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        organization_id=user.organization_id,
        organization_name=org.name if org else None,
        role=user.role,
        status=user.status,
        created_at=user.created_at,
        last_login=user.last_login,
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegister, request: Request, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email is already registered")

    base_slug = _slugify(payload.organization_name)
    slug = base_slug
    idx = 1
    while db.query(Organization).filter(Organization.slug == slug).first():
        slug = f"{base_slug}-{idx}"
        idx += 1

    org = Organization(
        name=payload.organization_name.strip(),
        slug=slug,
        industry=payload.industry,
        plan="Enterprise Trial",
    )
    db.add(org)
    db.flush()

    user = User(
        full_name=payload.full_name.strip(),
        email=payload.email.lower().strip(),
        password_hash=hash_password(payload.password),
        organization_id=org.id,
        role=ROLE_ORG_ADMIN,
        status="active",
        last_login=datetime.now(timezone.utc),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    write_audit_log(
        db,
        organization_id=org.id,
        user_id=user.id,
        action="user.registered",
        resource_type="user",
        resource_id=str(user.id),
        details={"email": user.email, "role": user.role},
        request=request,
    )

    token = create_access_token(
        subject=user.id,
        extra_claims={"org_id": org.id, "role": user.role},
    )
    return TokenResponse(access_token=token, user=_serialize_user(user, db))


@router.post("/login", response_model=TokenResponse)
def login(payload: UserLogin, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if user.status != "active":
        raise HTTPException(status_code=403, detail="Account is suspended or inactive")

    user.last_login = datetime.now(timezone.utc)
    db.commit()
    db.refresh(user)

    write_audit_log(
        db,
        organization_id=user.organization_id,
        user_id=user.id,
        action="user.login",
        resource_type="user",
        resource_id=str(user.id),
        request=request,
    )

    token = create_access_token(
        subject=user.id,
        extra_claims={"org_id": user.organization_id, "role": user.role},
    )
    return TokenResponse(access_token=token, user=_serialize_user(user, db))


@router.post("/logout")
def logout(request: Request, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    write_audit_log(
        db,
        organization_id=current_user.organization_id,
        user_id=current_user.id,
        action="user.logout",
        resource_type="user",
        resource_id=str(current_user.id),
        request=request,
    )
    return {"message": "Logged out successfully"}


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _serialize_user(current_user, db)


@router.put("/me", response_model=UserOut)
def update_profile(
    payload: ProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.full_name:
        current_user.full_name = payload.full_name.strip()
    if payload.new_password:
        if not payload.current_password or not verify_password(
            payload.current_password, current_user.password_hash
        ):
            raise HTTPException(status_code=400, detail="Current password is incorrect")
        current_user.password_hash = hash_password(payload.new_password)

    db.commit()
    db.refresh(current_user)
    return _serialize_user(current_user, db)


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    if not user:
        # Never leak account existence in production message, but still return 200
        return {
            "message": "If an account with that email exists, a password reset token has been generated.",
            "reset_token_preview": None,
        }
    token = create_password_reset_token(user.email)
    return {
        "message": "Password reset instructions generated. Use the reset token below in development/demo mode.",
        "reset_token_preview": token,
    }


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    email = verify_password_reset_token(payload.token)
    if not email:
        raise HTTPException(status_code=400, detail="Invalid or expired password reset token")
    user = db.query(User).filter(User.email == email).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.password_hash = hash_password(payload.new_password)
    db.commit()
    return {"message": "Password has been reset successfully"}
