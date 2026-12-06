import csv
import io
import json
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import (
    ADMIN_ROLES,
    WRITE_ROLES,
    get_current_user,
    require_roles,
    verify_api_key_header,
    write_audit_log,
)
from app.core.security import generate_api_key
from app.database.session import get_db
from app.models.customer import Customer
from app.models.operations import ApiKey, ImportJob, Webhook
from app.models.user import User
from app.schemas import ApiKeyCreate, CustomerCreate, WebhookCreate
from app.services.import_service import execute_import, preview_import_file

router = APIRouter(tags=["Data Import & Integrations"])


@router.post("/imports/preview")
async def preview_import(
    file: UploadFile = File(...),
    import_type: str = Form("customers"),
    current_user: User = Depends(require_roles(WRITE_ROLES)),
):
    content = await file.read()
    try:
        return preview_import_file(file.filename or "upload.csv", content, import_type=import_type)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to parse file: {exc}")


@router.post("/imports/execute")
async def run_import(
    request: Request,
    file: UploadFile = File(...),
    import_type: str = Form("customers"),
    mapping_json: str = Form("{}"),
    current_user: User = Depends(require_roles(WRITE_ROLES)),
    db: Session = Depends(get_db),
):
    content = await file.read()
    try:
        mapping = json.loads(mapping_json)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid mapping_json payload")

    try:
        res = execute_import(
            db,
            org_id=current_user.organization_id,
            user_id=current_user.id,
            filename=file.filename or "upload.csv",
            content=content,
            import_type=import_type,
            mapping=mapping,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Import failed: {exc}")

    write_audit_log(
        db,
        organization_id=current_user.organization_id,
        user_id=current_user.id,
        action="import.executed",
        resource_type="import",
        resource_id=str(res["import_id"]),
        details={"filename": res["filename"], "success": res["successful_records"], "failed": res["failed_records"]},
        request=request,
    )
    return res


@router.get("/imports/history")
def get_import_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    jobs = (
        db.query(ImportJob)
        .filter(ImportJob.organization_id == current_user.organization_id)
        .order_by(ImportJob.created_at.desc())
        .limit(50)
        .all()
    )
    return {
        "items": [
            {
                "id": j.id,
                "filename": j.filename,
                "import_type": j.import_type,
                "total_records": j.total_records,
                "successful_records": j.successful_records,
                "failed_records": j.failed_records,
                "status": j.status,
                "created_at": j.created_at,
            }
            for j in jobs
        ]
    }


@router.get("/imports/{import_id}/errors")
def download_import_errors(
    import_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = (
        db.query(ImportJob)
        .filter(ImportJob.id == import_id, ImportJob.organization_id == current_user.organization_id)
        .first()
    )
    if not job:
        raise HTTPException(status_code=404, detail="Import job not found")
    errors = json.loads(job.error_report_json or "[]")
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Row", "Email", "Error"])
    for err in errors:
        writer.writerow([err.get("row", ""), err.get("email", ""), err.get("error", "")])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=import_{import_id}_errors.csv"},
    )


# API Keys & Webhooks
@router.get("/integrations/api-keys")
def list_api_keys(
    current_user: User = Depends(require_roles(ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    keys = (
        db.query(ApiKey)
        .filter(ApiKey.organization_id == current_user.organization_id)
        .order_by(ApiKey.created_at.desc())
        .all()
    )
    return {
        "items": [
            {
                "id": k.id,
                "name": k.name,
                "key_prefix": k.key_prefix,
                "is_active": k.is_active,
                "last_used_at": k.last_used_at,
                "created_at": k.created_at,
            }
            for k in keys
        ]
    }


@router.post("/integrations/api-keys")
def create_api_key(
    payload: ApiKeyCreate,
    request: Request,
    current_user: User = Depends(require_roles(ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    raw_key, prefix, hashed = generate_api_key()
    key_obj = ApiKey(
        organization_id=current_user.organization_id,
        created_by_id=current_user.id,
        name=payload.name.strip(),
        key_prefix=prefix,
        key_hash=hashed,
        is_active=True,
    )
    db.add(key_obj)
    db.commit()
    db.refresh(key_obj)

    write_audit_log(
        db,
        organization_id=current_user.organization_id,
        user_id=current_user.id,
        action="api_key.created",
        resource_type="api_key",
        resource_id=str(key_obj.id),
        request=request,
    )
    return {
        "id": key_obj.id,
        "name": key_obj.name,
        "key_prefix": prefix,
        "secret_key": raw_key,
        "warning": "Store this API key securely now; it will not be shown again.",
    }


@router.delete("/integrations/api-keys/{key_id}")
def revoke_api_key(
    key_id: int,
    current_user: User = Depends(require_roles(ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    key_obj = (
        db.query(ApiKey)
        .filter(ApiKey.id == key_id, ApiKey.organization_id == current_user.organization_id)
        .first()
    )
    if not key_obj:
        raise HTTPException(status_code=404, detail="API key not found")
    key_obj.is_active = False
    db.commit()
    return {"message": "API key revoked"}


@router.get("/integrations/webhooks")
def list_webhooks(
    current_user: User = Depends(require_roles(ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    hooks = (
        db.query(Webhook)
        .filter(Webhook.organization_id == current_user.organization_id)
        .order_by(Webhook.created_at.desc())
        .all()
    )
    return {
        "items": [
            {
                "id": h.id,
                "name": h.name,
                "url": h.url,
                "event_types": json.loads(h.event_types_json or "[]"),
                "is_active": h.is_active,
                "last_triggered_at": h.last_triggered_at,
                "created_at": h.created_at,
            }
            for h in hooks
        ]
    }


@router.post("/integrations/webhooks")
def create_webhook(
    payload: WebhookCreate,
    current_user: User = Depends(require_roles(ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    hook = Webhook(
        organization_id=current_user.organization_id,
        created_by_id=current_user.id,
        name=payload.name.strip(),
        url=payload.url.strip(),
        event_types_json=json.dumps(payload.event_types),
        is_active=True,
    )
    db.add(hook)
    db.commit()
    db.refresh(hook)
    return {
        "id": hook.id,
        "name": hook.name,
        "url": hook.url,
        "event_types": payload.event_types,
        "is_active": hook.is_active,
    }


@router.delete("/integrations/webhooks/{hook_id}")
def delete_webhook(
    hook_id: int,
    current_user: User = Depends(require_roles(ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    hook = (
        db.query(Webhook)
        .filter(Webhook.id == hook_id, Webhook.organization_id == current_user.organization_id)
        .first()
    )
    if not hook:
        raise HTTPException(status_code=404, detail="Webhook not found")
    db.delete(hook)
    db.commit()
    return {"message": "Webhook deleted"}


# External REST Ingestion Endpoint (authenticated via X-API-Key)
@router.post("/external/customers")
def ingest_customer_via_api_key(
    payload: CustomerCreate,
    org_id: int = Depends(verify_api_key_header),
    db: Session = Depends(get_db),
):
    existing = (
        db.query(Customer)
        .filter(Customer.organization_id == org_id, Customer.email == payload.email.lower().strip())
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="Customer email already exists")
    cust = Customer(
        organization_id=org_id,
        first_name=payload.first_name.strip(),
        last_name=payload.last_name.strip(),
        email=payload.email.lower().strip(),
        phone=payload.phone,
        company_name=payload.company_name,
        industry=payload.industry,
        location=payload.location,
        region=payload.region,
        status=payload.status,
        source="REST API",
        is_synthetic=False,
    )
    db.add(cust)
    db.commit()
    db.refresh(cust)
    return {"id": cust.id, "email": cust.email, "status": "ingested"}
