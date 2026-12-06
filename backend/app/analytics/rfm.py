from datetime import datetime, timezone
from typing import Dict, List, Tuple
import pandas as pd
from sqlalchemy.orm import Session

from app.models.analytics import CustomerSegment
from app.models.customer import Customer
from app.models.sales import Order


SEGMENT_DESCRIPTIONS: Dict[str, str] = {
    "Champions": "Bought recently, buy often, and spend the most.",
    "Loyal Customers": "Spend good money regularly and respond well to upsells.",
    "Potential Loyalists": "Recent customers with average frequency who spent a solid amount.",
    "New Customers": "Bought most recently, but have low purchase frequency so far.",
    "Promising Customers": "Recent shoppers who haven't spent much yet.",
    "Customers Needing Attention": "Above-average recency, frequency, and monetary values—may slip if unengaged.",
    "At Risk": "Spent big money and purchased often, but long ago.",
    "Cannot Lose Them": "Made big purchases and often, but haven't returned for a long time.",
    "Hibernating": "Last purchase was long back, low spenders, and low number of orders.",
    "Lost Customers": "Lowest recency, frequency, and monetary scores.",
}


def _score_series(series: pd.Series, ascending: bool = True) -> pd.Series:
    """Assign 1-5 quintile scores safely even with duplicate values or small sample sizes."""
    if len(series) == 0:
        return pd.Series(dtype=int)
    ranked = series.rank(method="first", ascending=ascending)
    try:
        bins = pd.qcut(ranked, q=min(5, len(series)), labels=False, duplicates="drop")
        # Scale up to 1..5
        max_b = bins.max() if len(bins) else 0
        if max_b == 0:
            return pd.Series([3] * len(series), index=series.index)
        scaled = ((bins / max_b) * 4 + 1).round().astype(int)
        return scaled.clip(1, 5)
    except Exception:
        return pd.Series([3] * len(series), index=series.index)


def classify_rfm_segment(r: int, f: int, m: int, recency_days: int, frequency: int) -> Tuple[str, str]:
    if r >= 4 and f >= 4 and m >= 4:
        seg = "Champions"
    elif r >= 3 and f >= 4 and m >= 3:
        seg = "Loyal Customers"
    elif r >= 4 and f == 1:
        seg = "New Customers"
    elif r >= 4 and 2 <= f <= 3:
        seg = "Potential Loyalists"
    elif r == 3 and f <= 2 and m <= 3:
        seg = "Promising Customers"
    elif r <= 2 and f >= 4 and m >= 4:
        seg = "Cannot Lose Them"
    elif r <= 2 and f >= 3:
        seg = "At Risk"
    elif r == 3 and f == 3:
        seg = "Customers Needing Attention"
    elif r <= 2 and f == 2:
        seg = "Hibernating"
    else:
        seg = "Lost Customers"

    explanation = (
        f"Classified as {seg}: last purchase was {recency_days} days ago (R={r}/5), "
        f"placed {frequency} order(s) (F={f}/5), RFM score {r}{f}{m}. "
        f"{SEGMENT_DESCRIPTIONS.get(seg, '')}"
    )
    return seg, explanation


def run_rfm_segmentation(db: Session, org_id: int) -> Dict:
    now = datetime.now(timezone.utc)
    customers = db.query(Customer).filter(Customer.organization_id == org_id).all()
    if not customers:
        return {"processed": 0, "segments": []}

    orders = (
        db.query(Order)
        .filter(Order.organization_id == org_id, Order.status != "cancelled")
        .all()
    )

    order_rows = [
        {
            "customer_id": o.customer_id,
            "order_date": o.order_date.replace(tzinfo=timezone.utc)
            if o.order_date.tzinfo is None
            else o.order_date,
            "net_amount": float(o.net_amount),
        }
        for o in orders
    ]

    if order_rows:
        df_orders = pd.DataFrame(order_rows)
        agg = (
            df_orders.groupby("customer_id")
            .agg(
                last_date=("order_date", "max"),
                frequency=("order_date", "count"),
                monetary=("net_amount", "sum"),
            )
            .reset_index()
        )
        agg["recency_days"] = (now - agg["last_date"]).dt.days.clip(lower=0)
    else:
        agg = pd.DataFrame(columns=["customer_id", "recency_days", "frequency", "monetary"])

    cust_df = pd.DataFrame(
        [
            {
                "customer_id": c.id,
                "reg_days": max(
                    1,
                    (
                        now
                        - (
                            c.registration_date.replace(tzinfo=timezone.utc)
                            if c.registration_date.tzinfo is None
                            else c.registration_date
                        )
                    ).days,
                ),
            }
            for c in customers
        ]
    )
    merged = cust_df.merge(agg, on="customer_id", how="left")
    merged["recency_days"] = merged["recency_days"].fillna(merged["reg_days"]).astype(int)
    merged["frequency"] = merged["frequency"].fillna(0).astype(int)
    merged["monetary"] = merged["monetary"].fillna(0.0).astype(float)

    # For Recency, lower days is better (higher score)
    merged["r_score"] = _score_series(merged["recency_days"], ascending=False)
    merged["f_score"] = _score_series(merged["frequency"], ascending=True)
    merged["m_score"] = _score_series(merged["monetary"], ascending=True)

    # Clear existing segments for org and insert fresh
    db.query(CustomerSegment).filter(CustomerSegment.organization_id == org_id).delete()

    seg_records: List[CustomerSegment] = []
    for _, row in merged.iterrows():
        r = int(row["r_score"])
        f = int(row["f_score"])
        m = int(row["m_score"])
        rec_days = int(row["recency_days"])
        freq = int(row["frequency"])
        mon = round(float(row["monetary"]), 2)
        if freq == 0:
            seg_name = "New Customers" if rec_days <= 45 else "Lost Customers"
            explanation = (
                f"Classified as {seg_name}: 0 completed orders so far, registered {rec_days} days ago."
            )
            r, f, m = (4 if rec_days <= 45 else 1), 1, 1
        else:
            seg_name, explanation = classify_rfm_segment(r, f, m, rec_days, freq)

        seg_records.append(
            CustomerSegment(
                organization_id=org_id,
                customer_id=int(row["customer_id"]),
                recency_days=rec_days,
                frequency_count=freq,
                monetary_value=mon,
                r_score=r,
                f_score=f,
                m_score=m,
                rfm_score=f"{r}{f}{m}",
                segment_name=seg_name,
                explanation=explanation,
                calculated_at=now,
            )
        )

    db.bulk_save_objects(seg_records)
    db.commit()
    return get_segmentation_overview(db, org_id)


def get_segmentation_overview(db: Session, org_id: int) -> Dict:
    segments = (
        db.query(CustomerSegment, Customer)
        .join(Customer, CustomerSegment.customer_id == Customer.id)
        .filter(CustomerSegment.organization_id == org_id)
        .all()
    )
    if not segments:
        return {
            "processed": 0,
            "summary": [],
            "rfm_distribution": [],
            "growth_trends": [],
            "customers": [],
        }

    rows = []
    for seg, cust in segments:
        rows.append(
            {
                "customer_id": cust.id,
                "name": f"{cust.first_name} {cust.last_name}",
                "email": cust.email,
                "company_name": cust.company_name,
                "region": cust.region,
                "segment_name": seg.segment_name,
                "r_score": seg.r_score,
                "f_score": seg.f_score,
                "m_score": seg.m_score,
                "rfm_score": seg.rfm_score,
                "recency_days": seg.recency_days,
                "frequency_count": seg.frequency_count,
                "monetary_value": round(seg.monetary_value, 2),
                "explanation": seg.explanation,
                "registration_month": cust.registration_date.strftime("%Y-%m"),
            }
        )

    df = pd.DataFrame(rows)
    total_cust = len(df)
    total_rev = float(df["monetary_value"].sum()) or 1.0

    summary_df = (
        df.groupby("segment_name")
        .agg(
            customer_count=("customer_id", "count"),
            total_revenue=("monetary_value", "sum"),
            avg_monetary=("monetary_value", "mean"),
            avg_frequency=("frequency_count", "mean"),
            avg_recency=("recency_days", "mean"),
        )
        .reset_index()
        .sort_values("total_revenue", ascending=False)
    )

    summary = []
    for _, r in summary_df.iterrows():
        summary.append(
            {
                "segment": r["segment_name"],
                "description": SEGMENT_DESCRIPTIONS.get(r["segment_name"], ""),
                "customer_count": int(r["customer_count"]),
                "customer_share": round((r["customer_count"] / total_cust) * 100, 1),
                "total_revenue": round(float(r["total_revenue"]), 2),
                "revenue_share": round((float(r["total_revenue"]) / total_rev) * 100, 1),
                "avg_monetary": round(float(r["avg_monetary"]), 2),
                "avg_frequency": round(float(r["avg_frequency"]), 1),
                "avg_recency_days": round(float(r["avg_recency"]), 1),
            }
        )

    # RFM score distribution across R, F, M 1..5
    rfm_dist = []
    for score in range(1, 6):
        rfm_dist.append(
            {
                "score": f"Score {score}",
                "recency": int((df["r_score"] == score).sum()),
                "frequency": int((df["f_score"] == score).sum()),
                "monetary": int((df["m_score"] == score).sum()),
            }
        )

    # Segment growth trends by customer registration month (top 5 segments)
    top_segs = [s["segment"] for s in summary[:5]]
    trend_df = (
        df[df["segment_name"].isin(top_segs)]
        .groupby(["registration_month", "segment_name"])["customer_id"]
        .count()
        .unstack(fill_value=0)
        .sort_index()
        .tail(8)
    )
    growth_trends = []
    for month, row in trend_df.iterrows():
        entry = {"month": month}
        for s in top_segs:
            entry[s] = int(row.get(s, 0))
        growth_trends.append(entry)

    return {
        "processed": total_cust,
        "summary": summary,
        "rfm_distribution": rfm_dist,
        "growth_trends": growth_trends,
        "top_segments": top_segs,
        "customers": rows,
    }
