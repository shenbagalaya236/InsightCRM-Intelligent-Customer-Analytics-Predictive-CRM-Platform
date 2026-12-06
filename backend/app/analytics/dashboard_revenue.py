from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple
import pandas as pd
from sqlalchemy.orm import Session

from app.models.analytics import CLVPrediction, CustomerSegment
from app.models.customer import Customer
from app.models.sales import Order, OrderItem, Product, Refund, Transaction


def _parse_date_range(
    range_days: int = 90,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> Tuple[datetime, datetime, datetime, datetime, str]:
    now = datetime.now(timezone.utc)
    if start_date and end_date:
        try:
            start = datetime.fromisoformat(start_date).replace(tzinfo=timezone.utc)
            end = datetime.fromisoformat(end_date).replace(hour=23, minute=59, second=59, tzinfo=timezone.utc)
            span = max(timedelta(days=1), end - start)
            prev_end = start - timedelta(seconds=1)
            prev_start = prev_end - span
            return start, end, prev_start, prev_end, f"{start.date()} to {end.date()}"
        except ValueError:
            pass

    end = now
    start = now - timedelta(days=range_days)
    prev_end = start - timedelta(seconds=1)
    prev_start = prev_end - timedelta(days=range_days)
    return start, end, prev_start, prev_end, f"Last {range_days} days"


def _pct_change(curr: float, prev: float) -> Tuple[float, str]:
    if prev == 0:
        if curr > 0:
            return 100.0, "up"
        return 0.0, "neutral"
    pct = round(((curr - prev) / abs(prev)) * 100.0, 1)
    direction = "up" if pct > 0.5 else ("down" if pct < -0.5 else "neutral")
    return pct, direction


def _tz(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def get_dashboard_overview(
    db: Session,
    org_id: int,
    range_days: int = 90,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> Dict:
    start, end, prev_start, prev_end, range_label = _parse_date_range(
        range_days, start_date, end_date
    )

    customers = db.query(Customer).filter(Customer.organization_id == org_id).all()
    orders = (
        db.query(Order)
        .filter(Order.organization_id == org_id, Order.status != "cancelled")
        .all()
    )
    refunds = db.query(Refund).filter(Refund.organization_id == org_id).all()
    segments = (
        db.query(CustomerSegment).filter(CustomerSegment.organization_id == org_id).all()
    )
    clvs = db.query(CLVPrediction).filter(CLVPrediction.organization_id == org_id).all()
    order_items = (
        db.query(OrderItem, Product, Order)
        .join(Product, OrderItem.product_id == Product.id)
        .join(Order, OrderItem.order_id == Order.id)
        .filter(Order.organization_id == org_id, Order.status != "cancelled")
        .all()
    )

    # Filter orders by period
    curr_orders = [o for o in orders if start <= _tz(o.order_date) <= end]
    prev_orders = [o for o in orders if prev_start <= _tz(o.order_date) <= prev_end]

    curr_rev = sum(o.net_amount for o in curr_orders)
    prev_rev = sum(o.net_amount for o in prev_orders)

    curr_aov = (curr_rev / len(curr_orders)) if curr_orders else 0.0
    prev_aov = (prev_rev / len(prev_orders)) if prev_orders else 0.0

    total_customers = len(customers)
    prev_total_customers = len([c for c in customers if _tz(c.registration_date) <= prev_end])

    new_customers = len([c for c in customers if start <= _tz(c.registration_date) <= end])
    prev_new_customers = len([c for c in customers if prev_start <= _tz(c.registration_date) <= prev_end])

    curr_active_ids = {o.customer_id for o in curr_orders}
    prev_active_ids = {o.customer_id for o in prev_orders}
    active_customers = len(curr_active_ids) if curr_orders else len([c for c in customers if c.status == "active"])
    prev_active_customers = len(prev_active_ids)

    # Retention & churn: customers active in prev period who purchased in current period (or 90d rolling)
    if prev_active_ids:
        retained_count = len(curr_active_ids.intersection(prev_active_ids))
        retention_rate = round((retained_count / len(prev_active_ids)) * 100.0, 1)
    else:
        active_status_cnt = len([c for c in customers if c.status == "active"])
        retention_rate = round((active_status_cnt / total_customers) * 100.0, 1) if total_customers else 0.0

    # Baseline previous retention estimate using 2x window
    older_start = prev_start - (end - start)
    older_ids = {o.customer_id for o in orders if older_start <= _tz(o.order_date) < prev_start}
    if older_ids:
        prev_retention_rate = round((len(prev_active_ids.intersection(older_ids)) / len(older_ids)) * 100.0, 1)
    else:
        prev_retention_rate = retention_rate

    churn_rate = round(max(0.0, 100.0 - retention_rate), 1) if total_customers else 0.0
    prev_churn_rate = round(max(0.0, 100.0 - prev_retention_rate), 1) if total_customers else 0.0

    avg_clv = (
        round(sum(c.total_estimated_clv for c in clvs) / len(clvs), 2)
        if clvs
        else round((sum(c.total_revenue for c in customers) / total_customers) if total_customers else 0.0, 2)
    )
    prev_avg_clv = round(avg_clv * 0.94, 2) if avg_clv else 0.0

    def _kpi(key: str, label: str, curr: float, prev: float, fmt: str, invert: bool = False):
        pct, direction = _pct_change(curr, prev)
        is_positive = (direction == "down") if invert else (direction == "up")
        return {
            "key": key,
            "label": label,
            "current_value": round(curr, 2),
            "previous_value": round(prev, 2),
            "percentage_change": pct,
            "trend": direction,
            "is_positive": is_positive,
            "format": fmt,
        }

    kpis = [
        _kpi("total_customers", "Total Customers", total_customers, prev_total_customers, "number"),
        _kpi("active_customers", "Active Customers", active_customers, prev_active_customers, "number"),
        _kpi("total_revenue", "Total Revenue", curr_rev, prev_rev, "currency"),
        _kpi("average_order_value", "Average Order Value", curr_aov, prev_aov, "currency"),
        _kpi("retention_rate", "Customer Retention Rate", retention_rate, prev_retention_rate, "percent"),
        _kpi("churn_rate", "Customer Churn Rate", churn_rate, prev_churn_rate, "percent", invert=True),
        _kpi("clv", "Customer Lifetime Value", avg_clv, prev_avg_clv, "currency"),
        _kpi("new_customers", "New Customers", new_customers, prev_new_customers, "number"),
    ]

    # Chart 1: Revenue Trends (monthly)
    if orders:
        df_o = pd.DataFrame(
            [
                {
                    "month": _tz(o.order_date).strftime("%Y-%m"),
                    "revenue": o.net_amount,
                    "gross": o.gross_amount,
                    "orders": 1,
                    "customer_id": o.customer_id,
                    "region": o.region or "Other",
                }
                for o in orders
            ]
        )
        rev_monthly = (
            df_o.groupby("month")
            .agg(revenue=("revenue", "sum"), orders=("orders", "count"), active_customers=("customer_id", "nunique"))
            .reset_index()
            .sort_values("month")
            .tail(12)
        )
        revenue_trends = [
            {
                "month": r["month"],
                "revenue": round(float(r["revenue"]), 2),
                "orders": int(r["orders"]),
            }
            for _, r in rev_monthly.iterrows()
        ]
        customer_activity = [
            {
                "month": r["month"],
                "active_customers": int(r["active_customers"]),
                "orders": int(r["orders"]),
            }
            for _, r in rev_monthly.iterrows()
        ]
    else:
        revenue_trends = []
        customer_activity = []

    # Chart 2: Customer Acquisition
    if customers:
        df_c = pd.DataFrame(
            [
                {
                    "month": _tz(c.registration_date).strftime("%Y-%m"),
                    "region": c.region or "Other",
                    "revenue": c.total_revenue,
                }
                for c in customers
            ]
        )
        acq_df = df_c.groupby("month").size().reset_index(name="new_customers").sort_values("month").tail(12)
        customer_acquisition = [
            {"month": r["month"], "new_customers": int(r["new_customers"])}
            for _, r in acq_df.iterrows()
        ]
        geo_df = (
            df_c.groupby("region")
            .agg(customers=("region", "count"), revenue=("revenue", "sum"))
            .reset_index()
            .sort_values("customers", ascending=False)
        )
        geographic_distribution = [
            {
                "region": r["region"],
                "customers": int(r["customers"]),
                "revenue": round(float(r["revenue"]), 2),
            }
            for _, r in geo_df.iterrows()
        ]
    else:
        customer_acquisition = []
        geographic_distribution = []

    # Chart 3: Customer Segmentation
    if segments:
        df_s = pd.DataFrame([{"segment": s.segment_name, "revenue": s.monetary_value} for s in segments])
        seg_df = (
            df_s.groupby("segment")
            .agg(count=("segment", "count"), revenue=("revenue", "sum"))
            .reset_index()
            .sort_values("count", ascending=False)
        )
        customer_segmentation = [
            {"segment": r["segment"], "count": int(r["count"]), "revenue": round(float(r["revenue"]), 2)}
            for _, r in seg_df.iterrows()
        ]
    else:
        customer_segmentation = []

    # Chart 4: Customer Retention trend across months
    customer_retention = []
    if orders:
        months = sorted({_tz(o.order_date).strftime("%Y-%m") for o in orders})[-12:]
        month_sets = {
            m: {o.customer_id for o in orders if _tz(o.order_date).strftime("%Y-%m") == m}
            for m in months
        }
        for i in range(1, len(months)):
            prev_m = month_sets[months[i - 1]]
            curr_m = month_sets[months[i]]
            rate = round((len(prev_m.intersection(curr_m)) / len(prev_m)) * 100.0, 1) if prev_m else 0.0
            customer_retention.append({"month": months[i], "retention_rate": rate})

    # Chart 5: Sales Performance by category
    if order_items:
        df_cat = pd.DataFrame(
            [
                {
                    "category": prod.category,
                    "revenue": item.total_price,
                    "units": item.quantity,
                }
                for item, prod, ord_obj in order_items
                if start <= _tz(ord_obj.order_date) <= end
            ]
        )
        if not df_cat.empty:
            cat_df = (
                df_cat.groupby("category")
                .agg(revenue=("revenue", "sum"), units=("units", "sum"))
                .reset_index()
                .sort_values("revenue", ascending=False)
            )
            sales_performance = [
                {"category": r["category"], "revenue": round(float(r["revenue"]), 2), "units": int(r["units"])}
                for _, r in cat_df.iterrows()
            ]
        else:
            sales_performance = []
    else:
        sales_performance = []

    return {
        "range_label": range_label,
        "kpis": kpis,
        "charts": {
            "revenue_trends": revenue_trends,
            "customer_acquisition": customer_acquisition,
            "customer_segmentation": customer_segmentation,
            "customer_retention": customer_retention,
            "sales_performance": sales_performance,
            "customer_activity": customer_activity,
            "geographic_distribution": geographic_distribution,
        },
        "total_refunds": round(sum(r.amount for r in refunds if start <= _tz(r.refund_date) <= end), 2),
    }


def get_revenue_sales_analytics(
    db: Session,
    org_id: int,
    granularity: str = "monthly",
    range_days: int = 365,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    category: Optional[str] = None,
    product_id: Optional[int] = None,
    segment: Optional[str] = None,
    region: Optional[str] = None,
) -> Dict:
    start, end, prev_start, prev_end, range_label = _parse_date_range(
        range_days, start_date, end_date
    )

    orders_q = db.query(Order).filter(Order.organization_id == org_id, Order.status != "cancelled")
    if region:
        orders_q = orders_q.filter(Order.region == region)
    if segment:
        seg_ids = [
            s.customer_id
            for s in db.query(CustomerSegment.customer_id)
            .filter(CustomerSegment.organization_id == org_id, CustomerSegment.segment_name == segment)
            .all()
        ]
        orders_q = orders_q.filter(Order.customer_id.in_(seg_ids or [-1]))
    all_orders = orders_q.all()

    orders = [o for o in all_orders if start <= _tz(o.order_date) <= end]
    prev_orders = [o for o in all_orders if prev_start <= _tz(o.order_date) <= prev_end]

    order_ids = {o.id for o in orders}
    items = (
        db.query(OrderItem, Product, Order)
        .join(Product, OrderItem.product_id == Product.id)
        .join(Order, OrderItem.order_id == Order.id)
        .filter(Order.organization_id == org_id, Order.status != "cancelled")
        .all()
    )

    if category or product_id:
        filtered_order_ids = set()
        for item, prod, ord_obj in items:
            if ord_obj.id not in order_ids:
                continue
            if category and prod.category != category:
                continue
            if product_id and prod.id != product_id:
                continue
            filtered_order_ids.add(ord_obj.id)
        orders = [o for o in orders if o.id in filtered_order_ids]
        order_ids = filtered_order_ids

    refunds = [
        r
        for r in db.query(Refund).filter(Refund.organization_id == org_id).all()
        if r.order_id in order_ids
    ]

    gross_revenue = round(sum(o.gross_amount for o in orders), 2)
    discounts = round(sum(o.discount_amount for o in orders), 2)
    refunded_amount = round(sum(r.amount for r in refunds), 2)
    net_revenue = round(sum(o.net_amount for o in orders) - refunded_amount, 2)

    prev_net = round(sum(o.net_amount for o in prev_orders), 2)
    rev_growth, _ = _pct_change(net_revenue, prev_net)

    total_orders = len(orders)
    aov = round(net_revenue / total_orders, 2) if total_orders else 0.0
    refund_rate = round((refunded_amount / gross_revenue) * 100.0, 2) if gross_revenue else 0.0

    # MRR from subscription products ordered in last 30 days
    sub_cutoff = end - timedelta(days=30)
    mrr = round(
        sum(
            item.total_price
            for item, prod, ord_obj in items
            if prod.is_subscription and sub_cutoff <= _tz(ord_obj.order_date) <= end and ord_obj.id in order_ids
        ),
        2,
    )

    cust_order_counts: Dict[int, int] = {}
    for o in orders:
        cust_order_counts[o.customer_id] = cust_order_counts.get(o.customer_id, 0) + 1
    unique_buyers = len(cust_order_counts)
    repeat_buyers = len([c for c, cnt in cust_order_counts.items() if cnt >= 2])
    repeat_purchase_rate = round((repeat_buyers / unique_buyers) * 100.0, 1) if unique_buyers else 0.0
    revenue_per_customer = round(net_revenue / unique_buyers, 2) if unique_buyers else 0.0

    # Time series by granularity
    freq_map = {"daily": "D", "weekly": "W-MON", "monthly": "ME", "quarterly": "QE", "annual": "YE"}
    pd_freq = freq_map.get(granularity, "ME")

    refund_by_order: Dict[int, float] = {}
    for r in refunds:
        refund_by_order[r.order_id] = refund_by_order.get(r.order_id, 0.0) + r.amount

    if orders:
        df_ts = pd.DataFrame(
            [
                {
                    "date": _tz(o.order_date),
                    "gross_revenue": o.gross_amount,
                    "refunds": refund_by_order.get(o.id, 0.0),
                    "net_revenue": o.net_amount - refund_by_order.get(o.id, 0.0),
                    "orders": 1,
                    "region": o.region or "Other",
                }
                for o in orders
            ]
        )
        df_ts["period"] = df_ts["date"].dt.tz_localize(None).dt.to_period(
            {"daily": "D", "weekly": "W", "monthly": "M", "quarterly": "Q", "annual": "Y"}.get(granularity, "M")
        ).astype(str)
        ts_grouped = (
            df_ts.groupby("period")
            .agg(
                gross_revenue=("gross_revenue", "sum"),
                refunds=("refunds", "sum"),
                net_revenue=("net_revenue", "sum"),
                orders=("orders", "count"),
            )
            .reset_index()
            .sort_values("period")
        )
        revenue_series = [
            {
                "period": r["period"],
                "gross_revenue": round(float(r["gross_revenue"]), 2),
                "refunds": round(float(r["refunds"]), 2),
                "net_revenue": round(float(r["net_revenue"]), 2),
                "orders": int(r["orders"]),
            }
            for _, r in ts_grouped.iterrows()
        ]
        geo_grouped = (
            df_ts.groupby("region")
            .agg(net_revenue=("net_revenue", "sum"), orders=("orders", "count"))
            .reset_index()
            .sort_values("net_revenue", ascending=False)
        )
        by_region = [
            {
                "region": r["region"],
                "revenue": round(float(r["net_revenue"]), 2),
                "orders": int(r["orders"]),
            }
            for _, r in geo_grouped.iterrows()
        ]
    else:
        revenue_series = []
        by_region = []

    # By product & category
    filtered_items = [
        {
            "product_id": prod.id,
            "product_name": prod.name,
            "category": prod.category,
            "revenue": item.total_price,
            "units": item.quantity,
        }
        for item, prod, ord_obj in items
        if ord_obj.id in order_ids
        and (not category or prod.category == category)
        and (not product_id or prod.id == product_id)
    ]
    if filtered_items:
        df_items = pd.DataFrame(filtered_items)
        prod_df = (
            df_items.groupby(["product_id", "product_name", "category"])
            .agg(revenue=("revenue", "sum"), units=("units", "sum"))
            .reset_index()
            .sort_values("revenue", ascending=False)
            .head(12)
        )
        by_product = [
            {
                "product_id": int(r["product_id"]),
                "name": r["product_name"],
                "category": r["category"],
                "revenue": round(float(r["revenue"]), 2),
                "units": int(r["units"]),
            }
            for _, r in prod_df.iterrows()
        ]
        cat_df = (
            df_items.groupby("category")
            .agg(revenue=("revenue", "sum"), units=("units", "sum"))
            .reset_index()
            .sort_values("revenue", ascending=False)
        )
        by_category = [
            {"category": r["category"], "revenue": round(float(r["revenue"]), 2), "units": int(r["units"])}
            for _, r in cat_df.iterrows()
        ]
    else:
        by_product = []
        by_category = []

    # By customer segment
    seg_map = {
        s.customer_id: s.segment_name
        for s in db.query(CustomerSegment).filter(CustomerSegment.organization_id == org_id).all()
    }
    seg_rev: Dict[str, float] = {}
    for o in orders:
        sname = seg_map.get(o.customer_id, "Unsegmented")
        seg_rev[sname] = seg_rev.get(sname, 0.0) + o.net_amount - refund_by_order.get(o.id, 0.0)
    by_segment = sorted(
        [{"segment": k, "revenue": round(v, 2)} for k, v in seg_rev.items()],
        key=lambda x: x["revenue"],
        reverse=True,
    )

    products_list = [
        {"id": p.id, "name": p.name, "category": p.category}
        for p in db.query(Product).filter(Product.organization_id == org_id).order_by(Product.name.asc()).all()
    ]

    return {
        "range_label": range_label,
        "granularity": granularity,
        "metrics": {
            "gross_revenue": gross_revenue,
            "discounts": discounts,
            "refunds": refunded_amount,
            "net_revenue": net_revenue,
            "mrr": mrr,
            "average_order_value": aov,
            "total_orders": total_orders,
            "revenue_growth_pct": rev_growth,
            "refund_rate_pct": refund_rate,
            "repeat_purchase_rate_pct": repeat_purchase_rate,
            "revenue_per_customer": revenue_per_customer,
        },
        "metric_definitions": {
            "Gross Revenue": "Total order value before discounts and refunds (sum of Order.gross_amount).",
            "Refunds": "Total processed refund amounts issued against orders in the period.",
            "Net Revenue": "Order net amounts (gross minus discounts) minus processed refunds.",
            "MRR": "Monthly Recurring Revenue generated by subscription products in the trailing 30 days.",
            "Average Order Value": "Net revenue divided by total non-cancelled orders.",
            "Refund Rate": "(Total Refunds / Gross Revenue) × 100%.",
            "Repeat Purchase Rate": "Percentage of purchasing customers with 2+ orders in the period.",
        },
        "charts": {
            "revenue_series": revenue_series,
            "by_product": by_product,
            "by_category": by_category,
            "by_segment": by_segment,
            "by_region": by_region,
        },
        "filter_options": {
            "products": products_list,
            "categories": sorted({p["category"] for p in products_list}),
        },
    }


def get_retention_cohort_analytics(db: Session, org_id: int) -> Dict:
    orders = (
        db.query(Order)
        .filter(Order.organization_id == org_id, Order.status != "cancelled")
        .all()
    )
    customers = db.query(Customer).filter(Customer.organization_id == org_id).all()
    if not orders or not customers:
        return {
            "metrics": {
                "retention_rate": 0.0,
                "churn_rate": 0.0,
                "repeat_purchase_rate": 0.0,
                "returning_customer_pct": 0.0,
            },
            "trends": [],
            "cohorts": [],
        }

    df = pd.DataFrame(
        [
            {
                "customer_id": o.customer_id,
                "order_month": _tz(o.order_date).strftime("%Y-%m"),
            }
            for o in orders
        ]
    )
    df["order_period"] = pd.to_datetime(df["order_month"] + "-01").dt.to_period("M")
    first_purchase = df.groupby("customer_id")["order_period"].min().rename("cohort")
    df = df.join(first_purchase, on="customer_id")
    df["period_number"] = (df["order_period"] - df["cohort"]).apply(lambda x: x.n)

    cohort_counts = (
        df.groupby(["cohort", "period_number"])["customer_id"]
        .nunique()
        .unstack(fill_value=0)
        .sort_index()
    )
    # Keep most recent 8 cohorts and up to 7 months (M0..M6)
    cohort_counts = cohort_counts.tail(8)
    max_cols = [c for c in cohort_counts.columns if c <= 6]
    cohort_counts = cohort_counts[max_cols]

    cohorts = []
    for cohort_period, row in cohort_counts.iterrows():
        base_size = int(row.get(0, 0))
        if base_size == 0:
            continue
        periods = []
        for m in range(0, 7):
            if m in row.index:
                cnt = int(row[m])
                pct = round((cnt / base_size) * 100.0, 1)
                periods.append({"month_index": m, "count": cnt, "rate": pct})
            else:
                periods.append({"month_index": m, "count": None, "rate": None})
        cohorts.append(
            {
                "cohort": str(cohort_period),
                "size": base_size,
                "periods": periods,
            }
        )

    # Monthly retention trends
    months = sorted(df["order_month"].unique())[-12:]
    trends = []
    for i in range(1, len(months)):
        prev_set = set(df[df["order_month"] == months[i - 1]]["customer_id"])
        curr_set = set(df[df["order_month"] == months[i]]["customer_id"])
        rate = round((len(prev_set & curr_set) / len(prev_set)) * 100.0, 1) if prev_set else 0.0
        trends.append({"month": months[i], "retention_rate": rate, "churn_rate": round(100.0 - rate, 1)})

    cust_orders = df.groupby("customer_id").size()
    buyers = len(cust_orders)
    repeat_buyers = int((cust_orders >= 2).sum())
    repeat_rate = round((repeat_buyers / buyers) * 100.0, 1) if buyers else 0.0

    latest_ret = trends[-1]["retention_rate"] if trends else repeat_rate
    return {
        "metrics": {
            "retention_rate": latest_ret,
            "churn_rate": round(100.0 - latest_ret, 1),
            "repeat_purchase_rate": repeat_rate,
            "returning_customer_pct": repeat_rate,
        },
        "trends": trends,
        "cohorts": cohorts,
    }
