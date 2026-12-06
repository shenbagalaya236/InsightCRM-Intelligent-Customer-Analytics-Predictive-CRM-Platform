import io
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, write_audit_log
from app.database.session import get_db
from app.models.operations import Report
from app.models.user import User
from app.schemas import ReportGenerateRequest
from app.services.reports_service import (
    REPORT_TYPES,
    build_report_payload,
    generate_csv_bytes,
    generate_excel_bytes,
    generate_pdf_bytes,
    record_report_history,
)

router = APIRouter(prefix="/reports", tags=["Reports & Export Center"])


@router.get("/types")
def list_report_types():
    return {"types": REPORT_TYPES}


@router.get("/history")
def list_report_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Report)
        .filter(Report.organization_id == current_user.organization_id)
        .order_by(Report.created_at.desc())
        .limit(30)
        .all()
    )
    return {
        "items": [
            {
                "id": r.id,
                "report_type": r.report_type,
                "title": r.title,
                "format": r.format,
                "filters_json": r.filters_json,
                "created_at": r.created_at,
            }
            for r in rows
        ]
    }


@router.post("/preview")
def preview_report(
    payload: ReportGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.report_type not in REPORT_TYPES:
        raise HTTPException(status_code=400, detail="Unsupported report type")
    return build_report_payload(
        db,
        current_user.organization_id,
        report_type=payload.report_type,
        range_days=payload.range_days,
        start_date=payload.start_date,
        end_date=payload.end_date,
        segment=payload.segment,
        category=payload.category,
        region=payload.region,
    )


@router.post("/export")
def export_report(
    payload: ReportGenerateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.report_type not in REPORT_TYPES:
        raise HTTPException(status_code=400, detail="Unsupported report type")

    fmt = payload.format.lower()
    if fmt not in {"pdf", "xlsx", "csv"}:
        raise HTTPException(status_code=400, detail="Format must be pdf, xlsx, or csv")

    data = build_report_payload(
        db,
        current_user.organization_id,
        report_type=payload.report_type,
        range_days=payload.range_days,
        start_date=payload.start_date,
        end_date=payload.end_date,
        segment=payload.segment,
        category=payload.category,
        region=payload.region,
    )

    record_report_history(db, current_user.organization_id, current_user.id, data, fmt)
    write_audit_log(
        db,
        organization_id=current_user.organization_id,
        user_id=current_user.id,
        action="report.exported",
        resource_type="report",
        details={"report_type": payload.report_type, "format": fmt},
        request=request,
    )

    slug = payload.report_type.lower().replace(" ", "_")
    if fmt == "pdf":
        raw = generate_pdf_bytes(data)
        media = "application/pdf"
    elif fmt == "xlsx":
        raw = generate_excel_bytes(data)
        media = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        raw = generate_csv_bytes(data)
        media = "text/csv"

    return StreamingResponse(
        io.BytesIO(raw),
        media_type=media,
        headers={"Content-Disposition": f"attachment; filename={slug}.{fmt}"},
    )
