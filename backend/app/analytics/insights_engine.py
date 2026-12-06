import json
from datetime import datetime, timezone
from typing import Dict, List
from sqlalchemy.orm import Session

from app.analytics.dashboard_revenue import get_dashboard_overview, get_revenue_sales_analytics
from app.analytics.rfm import get_segmentation_overview
from app.models.analytics import CLVPrediction, ChurnPrediction, Insight


def generate_ai_insights(db: Session, org_id: int, range_days: int = 90) -> List[Dict]:
    """
    Deterministic Python analytics insights engine.
    Computes insights strictly from verified database metrics; never invents statistics
    and never sends customer PII to external services.
    """
    dash = get_dashboard_overview(db, org_id, range_days=range_days)
    rev = get_revenue_sales_analytics(db, org_id, range_days=range_days)
    seg = get_segmentation_overview(db, org_id)
    churns = db.query(ChurnPrediction).filter(ChurnPrediction.organization_id == org_id).all()
    clvs = db.query(CLVPrediction).filter(CLVPrediction.organization_id == org_id).all()

    kpi_map = {k["key"]: k for k in dash["kpis"]}
    rev_kpi = kpi_map.get("total_revenue", {})
    ret_kpi = kpi_map.get("retention_rate", {})
    aov_kpi = kpi_map.get("average_order_value", {})

    generated: List[Dict] = []
    label = dash["range_label"]

    # 1. Revenue Insight
    rev_pct = rev_kpi.get("percentage_change", 0.0)
    curr_rev = rev_kpi.get("current_value", 0.0)
    prev_rev = rev_kpi.get("previous_value", 0.0)
    if rev_pct >= 5:
        generated.append(
            {
                "category": "Revenue Insights",
                "importance": "high",
                "title": f"Net revenue grew {rev_pct}% vs. prior period",
                "description": (
                    f"Revenue reached ${curr_rev:,.2f} in the {label.lower()} window, "
                    f"compared to ${prev_rev:,.2f} in the preceding period."
                ),
                "recommendation": "Double down on top-performing acquisition channels and high-margin product bundles.",
                "supporting_metrics": {"current_revenue": curr_rev, "previous_revenue": prev_rev, "growth_pct": rev_pct},
            }
        )
    elif rev_pct <= -5:
        generated.append(
            {
                "category": "Revenue Insights",
                "importance": "critical",
                "title": f"Revenue declined by {abs(rev_pct)}% vs. prior period",
                "description": (
                    f"Revenue dropped from ${prev_rev:,.2f} to ${curr_rev:,.2f} over {label.lower()}."
                ),
                "recommendation": "Audit discount velocity, refund drivers, and reactivate lapsed high-spend accounts.",
                "supporting_metrics": {"current_revenue": curr_rev, "previous_revenue": prev_rev, "growth_pct": rev_pct},
            }
        )
    else:
        generated.append(
            {
                "category": "Revenue Insights",
                "importance": "medium",
                "title": f"Revenue remained steady at ${curr_rev:,.2f}",
                "description": f"Period-over-period revenue variance is {rev_pct:+.1f}% across {rev['metrics']['total_orders']} orders.",
                "recommendation": "Test targeted upsell campaigns for Loyal Customers to accelerate net expansion.",
                "supporting_metrics": {"current_revenue": curr_rev, "orders": rev["metrics"]["total_orders"]},
            }
        )

    # 2. Retention Insight
    ret_rate = ret_kpi.get("current_value", 0.0)
    repeat_rate = rev["metrics"]["repeat_purchase_rate_pct"]
    generated.append(
        {
            "category": "Retention Insights",
            "importance": "high" if ret_rate < 60 else "medium",
            "title": f"Customer retention stands at {ret_rate}% with {repeat_rate}% repeat buyers",
            "description": (
                f"Of previously active buyers, {ret_rate}% completed a repeat transaction during {label.lower()}."
            ),
            "recommendation": "Establish 30-day post-purchase onboarding checkpoints for first-time buyers.",
            "supporting_metrics": {"retention_rate_pct": ret_rate, "repeat_purchase_rate_pct": repeat_rate},
        }
    )

    # 3. Churn Alert
    high_risk = [c for c in churns if c.risk_level == "high"]
    med_risk = [c for c in churns if c.risk_level == "medium"]
    if high_risk:
        avg_prob = round(sum(c.churn_probability for c in high_risk) / len(high_risk) * 100, 1)
        generated.append(
            {
                "category": "Churn Alerts",
                "importance": "critical",
                "title": f"{len(high_risk)} customers flagged at high churn risk",
                "description": (
                    f"ML churn scoring identified {len(high_risk)} high-risk accounts (avg probability {avg_prob}%) "
                    f"and {len(med_risk)} medium-risk accounts requiring proactive outreach."
                ),
                "recommendation": "Review the Churn Risk queue and assign account managers for personal check-ins.",
                "supporting_metrics": {"high_risk_count": len(high_risk), "medium_risk_count": len(med_risk), "avg_risk_pct": avg_prob},
            }
        )

    # 4. Segmentation Insight
    if seg["summary"]:
        top_seg = seg["summary"][0]
        generated.append(
            {
                "category": "Customer Insights",
                "importance": "high",
                "title": f"{top_seg['segment']} contribute {top_seg['revenue_share']}% of tracked revenue",
                "description": (
                    f"{top_seg['customer_count']} customers ({top_seg['customer_share']}% of base) in "
                    f"'{top_seg['segment']}' generated ${top_seg['total_revenue']:,.2f} with avg spend ${top_seg['avg_monetary']:,.2f}."
                ),
                "recommendation": "Protect top-tier segments with VIP loyalty benefits while nurturing Potential Loyalists.",
                "supporting_metrics": {
                    "segment": top_seg["segment"],
                    "revenue_share_pct": top_seg["revenue_share"],
                    "customer_count": top_seg["customer_count"],
                },
            }
        )

    # 5. Sales Insights (Category & Refund Rate)
    by_cat = rev["charts"]["by_category"]
    if by_cat:
        leader = by_cat[0]
        generated.append(
            {
                "category": "Sales Insights",
                "importance": "medium",
                "title": f"{leader['category']} leads category sales with ${leader['revenue']:,.2f}",
                "description": (
                    f"{leader['category']} accounted for {leader['units']} units sold. "
                    f"Overall refund rate is {rev['metrics']['refund_rate_pct']}% and AOV is ${aov_kpi.get('current_value', 0):,.2f}."
                ),
                "recommendation": "Bundle complementary products with top-selling categories to raise Average Order Value.",
                "supporting_metrics": {"top_category": leader["category"], "category_revenue": leader["revenue"], "refund_rate_pct": rev["metrics"]["refund_rate_pct"]},
            }
        )

    # 6. Growth Opportunities (CLV & Regional expansion)
    if clvs:
        high_clv = [c for c in clvs if c.value_tier == "high"]
        total_est = round(sum(c.predicted_future_value for c in high_clv), 2)
        generated.append(
            {
                "category": "Growth Opportunities",
                "importance": "high",
                "title": f"{len(high_clv)} high-CLV accounts represent ${total_est:,.2f} in projected 12m value",
                "description": (
                    f"Regression modeling estimates high-tier customers will contribute ${total_est:,.2f} "
                    f"over the next 12 months based on historical purchase cadence."
                ),
                "recommendation": "Prioritize annual contract renewals and executive business reviews for high-CLV accounts.",
                "supporting_metrics": {"high_clv_accounts": len(high_clv), "projected_12m_value": total_est},
            }
        )

    # Persist snapshot to insights table (replace unreviewed auto-generated batch or append fresh)
    now = datetime.now(timezone.utc)
    db.query(Insight).filter(
        Insight.organization_id == org_id,
        Insight.is_reviewed.is_(False),
    ).delete()

    for item in generated:
        db.add(
            Insight(
                organization_id=org_id,
                category=item["category"],
                importance=item["importance"],
                title=item["title"],
                description=item["description"],
                recommendation=item["recommendation"],
                supporting_metrics_json=json.dumps(item["supporting_metrics"]),
                date_range_label=label,
                is_reviewed=False,
                created_at=now,
            )
        )
    db.commit()
    return list_insights(db, org_id)


def list_insights(db: Session, org_id: int) -> List[Dict]:
    rows = (
        db.query(Insight)
        .filter(Insight.organization_id == org_id)
        .order_by(Insight.is_reviewed.asc(), Insight.created_at.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "category": r.category,
            "importance": r.importance,
            "title": r.title,
            "description": r.description,
            "recommendation": r.recommendation,
            "supporting_metrics": json.loads(r.supporting_metrics_json or "{}"),
            "date_range_label": r.date_range_label,
            "is_reviewed": r.is_reviewed,
            "reviewed_at": r.reviewed_at,
            "created_at": r.created_at,
        }
        for r in rows
    ]
