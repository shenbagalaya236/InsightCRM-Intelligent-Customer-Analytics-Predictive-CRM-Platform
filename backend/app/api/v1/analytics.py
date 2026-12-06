import csv
import io
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.analytics.dashboard_revenue import (
    get_dashboard_overview,
    get_retention_cohort_analytics,
    get_revenue_sales_analytics,
)
from app.analytics.insights_engine import generate_ai_insights, list_insights
from app.analytics.rfm import get_segmentation_overview, run_rfm_segmentation
from app.api.deps import WRITE_ROLES, get_current_user, require_roles, write_audit_log
from app.database.session import get_db
from app.ml.churn import get_churn_dashboard, predict_single_customer_churn, train_and_predict_churn
from app.ml.clv import get_clv_dashboard, train_and_predict_clv
from app.models.analytics import Insight
from app.models.user import User

router = APIRouter(tags=["Analytics & ML"])


@router.get("/dashboard/overview")
def dashboard_overview(
    range_days: int = Query(90, ge=1, le=1825),
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_dashboard_overview(
        db,
        current_user.organization_id,
        range_days=range_days,
        start_date=start_date,
        end_date=end_date,
    )


@router.get("/segmentation")
def segmentation_overview(
    segment: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = get_segmentation_overview(db, current_user.organization_id)
    if data["processed"] == 0:
        data = run_rfm_segmentation(db, current_user.organization_id)
    if segment:
        data["customers"] = [c for c in data["customers"] if c["segment_name"] == segment]
    return data


@router.post("/segmentation/recalculate")
def recalculate_segmentation(
    request: Request,
    current_user: User = Depends(require_roles(WRITE_ROLES)),
    db: Session = Depends(get_db),
):
    data = run_rfm_segmentation(db, current_user.organization_id)
    write_audit_log(
        db,
        organization_id=current_user.organization_id,
        user_id=current_user.id,
        action="segmentation.recalculated",
        resource_type="customer_segments",
        request=request,
    )
    return data


@router.get("/segmentation/export/csv")
def export_segmentation_csv(
    segment: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = get_segmentation_overview(db, current_user.organization_id)
    rows = data["customers"]
    if segment:
        rows = [r for r in rows if r["segment_name"] == segment]
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Customer ID", "Name", "Email", "Segment", "RFM Score", "R", "F", "M", "Recency Days", "Orders", "Spend ($)", "Explanation"])
    for r in rows:
        writer.writerow([
            r["customer_id"], r["name"], r["email"], r["segment_name"], r["rfm_score"],
            r["r_score"], r["f_score"], r["m_score"], r["recency_days"], r["frequency_count"],
            r["monetary_value"], r["explanation"],
        ])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=insightcrm_segments.csv"},
    )


@router.get("/revenue/analytics")
def revenue_analytics(
    granularity: str = Query("monthly", pattern="^(daily|weekly|monthly|quarterly|annual)$"),
    range_days: int = Query(365, ge=1, le=1825),
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    category: Optional[str] = None,
    product_id: Optional[int] = None,
    segment: Optional[str] = None,
    region: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_revenue_sales_analytics(
        db,
        current_user.organization_id,
        granularity=granularity,
        range_days=range_days,
        start_date=start_date,
        end_date=end_date,
        category=category,
        product_id=product_id,
        segment=segment,
        region=region,
    )


@router.get("/retention/analytics")
def retention_analytics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_retention_cohort_analytics(db, current_user.organization_id)


@router.get("/churn/dashboard")
def churn_dashboard(
    risk_level: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = get_churn_dashboard(db, current_user.organization_id)
    if data["risk_summary"]["total_scored"] == 0:
        data = train_and_predict_churn(db, current_user.organization_id)
    if risk_level:
        data["customers"] = [c for c in data["customers"] if c["risk_level"] == risk_level]
    return data


@router.post("/churn/train")
def train_churn_models(
    request: Request,
    current_user: User = Depends(require_roles(WRITE_ROLES)),
    db: Session = Depends(get_db),
):
    data = train_and_predict_churn(db, current_user.organization_id)
    write_audit_log(
        db,
        organization_id=current_user.organization_id,
        user_id=current_user.id,
        action="ml.churn_trained",
        resource_type="churn_predictions",
        details={"best_model": data.get("best_model")},
        request=request,
    )
    return data


@router.get("/churn/predict/{customer_id}")
def predict_customer_churn(
    customer_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    res = predict_single_customer_churn(db, current_user.organization_id, customer_id)
    if "error" in res:
        raise HTTPException(status_code=404, detail=res["error"])
    return res


@router.get("/clv/dashboard")
def clv_dashboard(
    tier: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = get_clv_dashboard(db, current_user.organization_id)
    if not data["customers"]:
        data = train_and_predict_clv(db, current_user.organization_id)
    if tier:
        data["customers"] = [c for c in data["customers"] if c["value_tier"] == tier]
    return data


@router.post("/clv/train")
def train_clv_models(
    request: Request,
    current_user: User = Depends(require_roles(WRITE_ROLES)),
    db: Session = Depends(get_db),
):
    data = train_and_predict_clv(db, current_user.organization_id)
    write_audit_log(
        db,
        organization_id=current_user.organization_id,
        user_id=current_user.id,
        action="ml.clv_trained",
        resource_type="clv_predictions",
        details={"best_model": data.get("best_model")},
        request=request,
    )
    return data


@router.get("/insights")
def get_insights(
    category: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = list_insights(db, current_user.organization_id)
    if not items:
        items = generate_ai_insights(db, current_user.organization_id)
    if category:
        items = [i for i in items if i["category"] == category]
    return {"items": items}


@router.post("/insights/generate")
def regenerate_insights(
    range_days: int = Query(90, ge=7, le=365),
    current_user: User = Depends(require_roles(WRITE_ROLES)),
    db: Session = Depends(get_db),
):
    items = generate_ai_insights(db, current_user.organization_id, range_days=range_days)
    return {"items": items}


@router.post("/insights/{insight_id}/review")
def mark_insight_reviewed(
    insight_id: int,
    reviewed: bool = True,
    current_user: User = Depends(require_roles(WRITE_ROLES)),
    db: Session = Depends(get_db),
):
    item = (
        db.query(Insight)
        .filter(Insight.id == insight_id, Insight.organization_id == current_user.organization_id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Insight not found")
    item.is_reviewed = reviewed
    item.reviewed_by_id = current_user.id if reviewed else None
    item.reviewed_at = datetime.now(timezone.utc) if reviewed else None
    db.commit()
    return {"id": item.id, "is_reviewed": item.is_reviewed}
