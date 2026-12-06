import csv
import io
import json
import math
from datetime import datetime, timedelta, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import asc, desc, or_
from sqlalchemy.orm import Session

from app.api.deps import (
    WRITE_ROLES,
    get_current_user,
    get_effective_org_id,
    require_roles,
    write_audit_log,
)
from app.database.session import get_db
from app.models.analytics import CLVPrediction, ChurnPrediction, CustomerSegment
from app.models.customer import Customer
from app.models.sales import Order, Refund, Transaction
from app.models.user import User
from app.schemas import CustomerCreate, CustomerListResponse, CustomerOut, CustomerUpdate

router = APIRouter(prefix="/customers", tags=["Customers"])


def _apply_customer_filters(
    query,
    org_id: int,
    search: Optional[str],
    status_filter: Optional[str],
    segment_filter: Optional[str],
    location: Optional[str],
    industry: Optional[str],
    region: Optional[str],
    start_date: Optional[str],
    end_date: Optional[str],
):
    query = query.filter(Customer.organization_id == org_id)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Customer.first_name.ilike(term),
                Customer.last_name.ilike(term),
                Customer.email.ilike(term),
                Customer.company_name.ilike(term),
                Customer.location.ilike(term),
            )
        )
    if status_filter:
        if status_filter == "new":
            cutoff = datetime.now(timezone.utc) - timedelta(days=30)
            query = query.filter(Customer.registration_date >= cutoff)
        elif status_filter == "high_value":
            query = query.filter(Customer.total_revenue >= 2500.0)
        elif status_filter == "at_risk":
            query = query.filter(Customer.status == "at_risk")
        else:
            query = query.filter(Customer.status == status_filter)
    if location:
        query = query.filter(Customer.location.ilike(f"%{location}%"))
    if industry:
        query = query.filter(Customer.industry == industry)
    if region:
        query = query.filter(Customer.region == region)
    if start_date:
        try:
            dt = datetime.fromisoformat(start_date)
            query = query.filter(Customer.registration_date >= dt)
        except ValueError:
            pass
    if end_date:
        try:
            dt = datetime.fromisoformat(end_date)
            query = query.filter(Customer.registration_date <= dt)
        except ValueError:
            pass
    return query


@router.get("", response_model=CustomerListResponse)
def list_customers(
    search: Optional[str] = None,
    status_filter: Optional[str] = Query(None, alias="status"),
    segment: Optional[str] = None,
    location: Optional[str] = None,
    industry: Optional[str] = None,
    region: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    sort_by: str = "total_revenue",
    sort_dir: str = "desc",
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    organization_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    org_id = get_effective_org_id(current_user, organization_id)
    query = _apply_customer_filters(
        db.query(Customer),
        org_id,
        search,
        status_filter,
        segment,
        location,
        industry,
        region,
        start_date,
        end_date,
    )
    if segment:
        seg_customer_ids = [
            s.customer_id
            for s in db.query(CustomerSegment.customer_id)
            .filter(CustomerSegment.organization_id == org_id, CustomerSegment.segment_name == segment)
            .all()
        ]
        query = query.filter(Customer.id.in_(seg_customer_ids or [-1]))

    sort_col = getattr(Customer, sort_by, Customer.total_revenue)
    order_fn = desc(sort_col) if sort_dir.lower() == "desc" else asc(sort_col)

    total = query.count()
    items = (
        query.order_by(order_fn)
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    total_pages = max(1, math.ceil(total / page_size))
    return CustomerListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/filters/options")
def get_customer_filter_options(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    org_id = current_user.organization_id
    industries = sorted(
        {r[0] for r in db.query(Customer.industry).filter(Customer.organization_id == org_id).distinct() if r[0]}
    )
    regions = sorted(
        {r[0] for r in db.query(Customer.region).filter(Customer.organization_id == org_id).distinct() if r[0]}
    )
    locations = sorted(
        {r[0] for r in db.query(Customer.location).filter(Customer.organization_id == org_id).distinct() if r[0]}
    )
    return {"industries": industries, "regions": regions, "locations": locations}


@router.get("/export/csv")
def export_customers_csv(
    search: Optional[str] = None,
    status_filter: Optional[str] = Query(None, alias="status"),
    industry: Optional[str] = None,
    region: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    org_id = current_user.organization_id
    query = _apply_customer_filters(
        db.query(Customer), org_id, search, status_filter, None, None, industry, region, None, None
    )
    customers = query.order_by(Customer.total_revenue.desc()).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "ID",
            "First Name",
            "Last Name",
            "Email",
            "Phone",
            "Company",
            "Industry",
            "Location",
            "Region",
            "Status",
            "Source",
            "Total Purchases",
            "Total Revenue",
            "Registration Date",
            "Last Purchase Date",
        ]
    )
    for c in customers:
        writer.writerow(
            [
                c.id,
                c.first_name,
                c.last_name,
                c.email,
                c.phone or "",
                c.company_name or "",
                c.industry or "",
                c.location or "",
                c.region or "",
                c.status,
                c.source or "",
                c.total_purchases,
                round(c.total_revenue, 2),
                c.registration_date.isoformat() if c.registration_date else "",
                c.last_purchase_date.isoformat() if c.last_purchase_date else "",
            ]
        )
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=insightcrm_customers.csv"},
    )


@router.post("", response_model=CustomerOut, status_code=status.HTTP_201_CREATED)
def create_customer(
    payload: CustomerCreate,
    request: Request,
    current_user: User = Depends(require_roles(WRITE_ROLES)),
    db: Session = Depends(get_db),
):
    org_id = current_user.organization_id
    existing = (
        db.query(Customer)
        .filter(Customer.organization_id == org_id, Customer.email == payload.email.lower().strip())
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="A customer with this email already exists in your organization")

    customer = Customer(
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
        source=payload.source,
        assigned_account_manager_id=payload.assigned_account_manager_id,
        registration_date=datetime.now(timezone.utc),
        last_interaction_date=datetime.now(timezone.utc),
        is_synthetic=False,
    )
    db.add(customer)
    db.commit()
    db.refresh(customer)

    write_audit_log(
        db,
        organization_id=org_id,
        user_id=current_user.id,
        action="customer.created",
        resource_type="customer",
        resource_id=str(customer.id),
        details={"email": customer.email},
        request=request,
    )
    return customer


@router.post("/bulk", status_code=status.HTTP_201_CREATED)
def bulk_create_customers(
    records: List[CustomerCreate],
    request: Request,
    current_user: User = Depends(require_roles(WRITE_ROLES)),
    db: Session = Depends(get_db),
):
    org_id = current_user.organization_id
    existing_emails = {
        e[0]
        for e in db.query(Customer.email).filter(Customer.organization_id == org_id).all()
    }
    created = 0
    skipped = 0
    for rec in records:
        email = rec.email.lower().strip()
        if email in existing_emails:
            skipped += 1
            continue
        existing_emails.add(email)
        db.add(
            Customer(
                organization_id=org_id,
                first_name=rec.first_name.strip(),
                last_name=rec.last_name.strip(),
                email=email,
                phone=rec.phone,
                company_name=rec.company_name,
                industry=rec.industry,
                location=rec.location,
                region=rec.region,
                status=rec.status,
                source=rec.source,
                registration_date=datetime.now(timezone.utc),
                is_synthetic=False,
            )
        )
        created += 1
    db.commit()
    write_audit_log(
        db,
        organization_id=org_id,
        user_id=current_user.id,
        action="customer.bulk_created",
        resource_type="customer",
        details={"created": created, "skipped": skipped},
        request=request,
    )
    return {"created": created, "skipped": skipped}


@router.get("/{customer_id}")
def get_customer_profile(
    customer_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    customer = (
        db.query(Customer)
        .filter(Customer.id == customer_id, Customer.organization_id == current_user.organization_id)
        .first()
    )
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")

    orders = (
        db.query(Order)
        .filter(Order.customer_id == customer.id, Order.organization_id == current_user.organization_id)
        .order_by(Order.order_date.desc())
        .all()
    )
    transactions = (
        db.query(Transaction)
        .filter(Transaction.customer_id == customer.id, Transaction.organization_id == current_user.organization_id)
        .order_by(Transaction.transaction_date.desc())
        .all()
    )
    refunds = (
        db.query(Refund)
        .filter(Refund.customer_id == customer.id, Refund.organization_id == current_user.organization_id)
        .order_by(Refund.refund_date.desc())
        .all()
    )
    segment = (
        db.query(CustomerSegment)
        .filter(CustomerSegment.customer_id == customer.id, CustomerSegment.organization_id == current_user.organization_id)
        .order_by(CustomerSegment.calculated_at.desc())
        .first()
    )
    churn = (
        db.query(ChurnPrediction)
        .filter(ChurnPrediction.customer_id == customer.id, ChurnPrediction.organization_id == current_user.organization_id)
        .order_by(ChurnPrediction.predicted_at.desc())
        .first()
    )
    clv = (
        db.query(CLVPrediction)
        .filter(CLVPrediction.customer_id == customer.id, CLVPrediction.organization_id == current_user.organization_id)
        .order_by(CLVPrediction.predicted_at.desc())
        .first()
    )

    total_spent = sum(o.net_amount for o in orders if o.status != "cancelled")
    aov = round(total_spent / len(orders), 2) if orders else 0.0

    timeline = []
    for o in orders[:15]:
        timeline.append(
            {
                "type": "order",
                "date": o.order_date.isoformat(),
                "title": f"Order {o.order_number} ({o.status})",
                "amount": round(o.net_amount, 2),
                "channel": o.channel,
            }
        )
    for r in refunds[:10]:
        timeline.append(
            {
                "type": "refund",
                "date": r.refund_date.isoformat(),
                "title": f"Refund processed: {r.reason}",
                "amount": -round(r.amount, 2),
                "channel": "Support",
            }
        )
    timeline.sort(key=lambda x: x["date"], reverse=True)

    return {
        "customer": CustomerOut.model_validate(customer),
        "metrics": {
            "total_spending": round(total_spent, 2),
            "average_order_value": aov,
            "total_orders": len(orders),
            "refund_count": len(refunds),
            "historical_clv": round(clv.historical_value if clv else total_spent, 2),
            "predicted_future_clv": round(clv.predicted_future_value, 2) if clv else None,
            "total_estimated_clv": round(clv.total_estimated_clv, 2) if clv else round(total_spent, 2),
        },
        "segment": {
            "segment_name": segment.segment_name,
            "rfm_score": segment.rfm_score,
            "r_score": segment.r_score,
            "f_score": segment.f_score,
            "m_score": segment.m_score,
            "explanation": segment.explanation,
        }
        if segment
        else None,
        "churn_risk": {
            "churn_probability": round(churn.churn_probability, 4),
            "risk_level": churn.risk_level,
            "predicted_churn": churn.predicted_churn,
            "confirmed_churn": churn.confirmed_churn,
            "top_factors": json.loads(churn.top_factors_json or "[]"),
            "recommendations": json.loads(churn.recommendations_json or "[]"),
        }
        if churn
        else None,
        "orders": [
            {
                "id": o.id,
                "order_number": o.order_number,
                "order_date": o.order_date,
                "status": o.status,
                "gross_amount": round(o.gross_amount, 2),
                "discount_amount": round(o.discount_amount, 2),
                "net_amount": round(o.net_amount, 2),
                "channel": o.channel,
            }
            for o in orders
        ],
        "transactions": [
            {
                "id": t.id,
                "reference_code": t.reference_code,
                "transaction_date": t.transaction_date,
                "amount": round(t.amount, 2),
                "payment_method": t.payment_method,
                "status": t.status,
            }
            for t in transactions
        ],
        "timeline": timeline,
    }


@router.put("/{customer_id}", response_model=CustomerOut)
def update_customer(
    customer_id: int,
    payload: CustomerUpdate,
    request: Request,
    current_user: User = Depends(require_roles(WRITE_ROLES)),
    db: Session = Depends(get_db),
):
    customer = (
        db.query(Customer)
        .filter(Customer.id == customer_id, Customer.organization_id == current_user.organization_id)
        .first()
    )
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")

    update_data = payload.model_dump(exclude_unset=True)
    for field, val in update_data.items():
        if field == "email" and val:
            val = val.lower().strip()
        setattr(customer, field, val)
    customer.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(customer)

    write_audit_log(
        db,
        organization_id=current_user.organization_id,
        user_id=current_user.id,
        action="customer.updated",
        resource_type="customer",
        resource_id=str(customer.id),
        request=request,
    )
    return customer


@router.delete("/{customer_id}")
def delete_customer(
    customer_id: int,
    request: Request,
    current_user: User = Depends(require_roles(WRITE_ROLES)),
    db: Session = Depends(get_db),
):
    customer = (
        db.query(Customer)
        .filter(Customer.id == customer_id, Customer.organization_id == current_user.organization_id)
        .first()
    )
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    db.delete(customer)
    db.commit()

    write_audit_log(
        db,
        organization_id=current_user.organization_id,
        user_id=current_user.id,
        action="customer.deleted",
        resource_type="customer",
        resource_id=str(customer_id),
        request=request,
    )
    return {"message": "Customer deleted"}
