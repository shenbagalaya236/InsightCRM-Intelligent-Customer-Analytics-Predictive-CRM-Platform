import os
from datetime import datetime, timedelta, timezone
from typing import Dict, List
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sqlalchemy.orm import Session

from app.models.analytics import CLVPrediction, CustomerSegment
from app.models.customer import Customer
from app.models.sales import Order

MODELS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "saved_models")
os.makedirs(MODELS_DIR, exist_ok=True)

CLV_FEATURES = [
    "historical_value",
    "average_order_value",
    "purchase_frequency",
    "customer_tenure_days",
    "order_count",
    "recency_days",
]


def _tz(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def train_and_predict_clv(db: Session, org_id: int) -> Dict:
    now = datetime.now(timezone.utc)
    customers = db.query(Customer).filter(Customer.organization_id == org_id).all()
    orders = (
        db.query(Order)
        .filter(Order.organization_id == org_id, Order.status != "cancelled")
        .all()
    )
    if not customers or not orders:
        return {"trained": False, "message": "Insufficient customer or order records for CLV prediction."}

    cutoff = now - timedelta(days=180)
    orders_by_cust: Dict[int, List[Order]] = {}
    for o in orders:
        orders_by_cust.setdefault(o.customer_id, []).append(o)

    # Build training set: features up to cutoff, target = spend in (cutoff, now] scaled to 12m
    train_rows = []
    score_rows = []
    for c in customers:
        reg_dt = _tz(c.registration_date) or now
        cust_orders = orders_by_cust.get(c.id, [])

        # Current scoring features (all history up to now)
        tenure_all = max(1, (now - reg_dt).days)
        total_all = sum(float(o.net_amount) for o in cust_orders)
        cnt_all = len(cust_orders)
        aov_all = total_all / cnt_all if cnt_all else 0.0
        freq_all = cnt_all / max(1.0, tenure_all / 30.0)
        rec_all = (
            max(0, (now - max(_tz(o.order_date) for o in cust_orders)).days)
            if cust_orders
            else tenure_all
        )
        score_rows.append(
            {
                "customer_id": c.id,
                "historical_value": round(total_all, 2),
                "average_order_value": round(aov_all, 2),
                "purchase_frequency": round(freq_all, 4),
                "customer_tenure_days": tenure_all,
                "order_count": cnt_all,
                "recency_days": rec_all,
            }
        )

        # Historical training observation if registered before cutoff
        if reg_dt < cutoff:
            past_orders = [o for o in cust_orders if _tz(o.order_date) <= cutoff]
            fut_orders = [o for o in cust_orders if _tz(o.order_date) > cutoff]
            past_val = sum(float(o.net_amount) for o in past_orders)
            past_cnt = len(past_orders)
            past_tenure = max(1, (cutoff - reg_dt).days)
            past_rec = (
                max(0, (cutoff - max(_tz(o.order_date) for o in past_orders)).days)
                if past_orders
                else past_tenure
            )
            fut_12m_target = sum(float(o.net_amount) for o in fut_orders) * 2.0  # 6m -> 12m annualized
            train_rows.append(
                {
                    "historical_value": past_val,
                    "average_order_value": (past_val / past_cnt) if past_cnt else 0.0,
                    "purchase_frequency": past_cnt / max(1.0, past_tenure / 30.0),
                    "customer_tenure_days": past_tenure,
                    "order_count": past_cnt,
                    "recency_days": past_rec,
                    "target_future_12m": fut_12m_target,
                }
            )

    df_score = pd.DataFrame(score_rows)
    df_train = pd.DataFrame(train_rows)

    if len(df_train) < 25:
        # Fallback synthetic future projection target from annualized run-rate
        df_train = df_score.copy()
        df_train["target_future_12m"] = (
            df_train["average_order_value"] * df_train["purchase_frequency"] * 12.0 * 0.75
        )

    X = df_train[CLV_FEATURES].fillna(0.0)
    y = df_train["target_future_12m"].fillna(0.0)

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.25, random_state=42)

    candidates = {
        "Linear Regression": Pipeline([("scaler", StandardScaler()), ("reg", LinearRegression())]),
        "Random Forest Regressor": RandomForestRegressor(n_estimators=120, max_depth=8, random_state=42),
        "Gradient Boosting Regressor": GradientBoostingRegressor(
            n_estimators=100, learning_rate=0.08, max_depth=3, random_state=42
        ),
    }

    comparisons = []
    best_name = None
    best_model = None
    best_rmse = float("inf")

    for name, model in candidates.items():
        model.fit(X_train, y_train)
        preds = np.clip(model.predict(X_test), 0.0, None)
        mae = float(mean_absolute_error(y_test, preds))
        rmse = float(root_mean_squared_error(y_test, preds))
        r2 = float(r2_score(y_test, preds)) if len(y_test) > 1 else 0.0
        comparisons.append(
            {
                "model_name": name,
                "mae": round(mae, 2),
                "rmse": round(rmse, 2),
                "r2": round(r2, 4),
            }
        )
        if rmse < best_rmse:
            best_rmse = rmse
            best_name = name
            best_model = model

    model_path = os.path.join(MODELS_DIR, f"clv_org_{org_id}.joblib")
    joblib.dump(
        {"model_name": best_name, "model": best_model, "features": CLV_FEATURES, "metrics": comparisons},
        model_path,
    )

    preds_future = np.clip(best_model.predict(df_score[CLV_FEATURES].fillna(0.0)), 0.0, None)
    df_score["predicted_future_value"] = preds_future
    df_score["total_estimated_clv"] = df_score["historical_value"] + df_score["predicted_future_value"]

    q75 = float(df_score["total_estimated_clv"].quantile(0.75)) if len(df_score) else 0.0
    q40 = float(df_score["total_estimated_clv"].quantile(0.40)) if len(df_score) else 0.0

    db.query(CLVPrediction).filter(CLVPrediction.organization_id == org_id).delete()

    clv_objs = []
    for idx, row in df_score.iterrows():
        tot = float(row["total_estimated_clv"])
        fut = float(row["predicted_future_value"])
        tier = "high" if tot >= q75 else ("medium" if tot >= q40 else "low")
        high_prob = min(0.99, round(tot / max(1.0, q75 * 1.4), 3))
        exp_orders = round(float(row["purchase_frequency"]) * 12.0 * (0.85 if row["recency_days"] < 90 else 0.45), 1)

        clv_objs.append(
            CLVPrediction(
                organization_id=org_id,
                customer_id=int(row["customer_id"]),
                model_name=best_name,
                historical_value=round(float(row["historical_value"]), 2),
                predicted_future_value=round(fut, 2),
                total_estimated_clv=round(tot, 2),
                expected_orders_next_12m=max(0.0, exp_orders),
                value_tier=tier,
                high_value_probability=high_prob,
                predicted_at=now,
            )
        )

    db.bulk_save_objects(clv_objs)
    db.commit()
    return get_clv_dashboard(db, org_id, model_comparisons=comparisons, best_model_name=best_name)


def get_clv_dashboard(
    db: Session,
    org_id: int,
    model_comparisons: List[Dict] | None = None,
    best_model_name: str | None = None,
) -> Dict:
    model_path = os.path.join(MODELS_DIR, f"clv_org_{org_id}.joblib")
    if model_comparisons is None and os.path.exists(model_path):
        try:
            saved = joblib.load(model_path)
            model_comparisons = saved.get("metrics", [])
            best_model_name = saved.get("model_name")
        except Exception:
            model_comparisons = []

    rows = (
        db.query(CLVPrediction, Customer)
        .join(Customer, CLVPrediction.customer_id == Customer.id)
        .filter(CLVPrediction.organization_id == org_id)
        .order_by(CLVPrediction.total_estimated_clv.desc())
        .all()
    )
    seg_map = {
        s.customer_id: s.segment_name
        for s in db.query(CustomerSegment).filter(CustomerSegment.organization_id == org_id).all()
    }

    if not rows:
        return {
            "best_model": "Not Trained",
            "model_comparisons": [],
            "summary": {},
            "distribution": [],
            "by_segment": [],
            "by_region": [],
            "trends": [],
            "customers": [],
            "limitations": "No CLV predictions calculated yet.",
        }

    customers_out = []
    for cp, cust in rows:
        customers_out.append(
            {
                "customer_id": cust.id,
                "name": f"{cust.first_name} {cust.last_name}",
                "email": cust.email,
                "company_name": cust.company_name,
                "region": cust.region or "Other",
                "segment": seg_map.get(cust.id, "Unsegmented"),
                "historical_value": round(cp.historical_value, 2),
                "predicted_future_value": round(cp.predicted_future_value, 2),
                "total_estimated_clv": round(cp.total_estimated_clv, 2),
                "expected_orders_next_12m": round(cp.expected_orders_next_12m, 1),
                "value_tier": cp.value_tier,
                "high_value_probability": round(cp.high_value_probability, 3),
                "registration_month": cust.registration_date.strftime("%Y-%m"),
            }
        )

    df = pd.DataFrame(customers_out)
    avg_hist = round(float(df["historical_value"].mean()), 2)
    avg_fut = round(float(df["predicted_future_value"].mean()), 2)
    avg_tot = round(float(df["total_estimated_clv"].mean()), 2)
    total_fut = round(float(df["predicted_future_value"].sum()), 2)
    high_cnt = int((df["value_tier"] == "high").sum())

    # Distribution buckets
    bins = [0, 500, 1500, 3500, 7500, float("inf")]
    labels = ["$0-$500", "$500-$1.5k", "$1.5k-$3.5k", "$3.5k-$7.5k", "$7.5k+"]
    df["bucket"] = pd.cut(df["total_estimated_clv"], bins=bins, labels=labels, include_lowest=True)
    dist = [
        {"bucket": lbl, "customers": int((df["bucket"] == lbl).sum())}
        for lbl in labels
    ]

    by_seg = (
        df.groupby("segment")
        .agg(avg_clv=("total_estimated_clv", "mean"), customers=("customer_id", "count"))
        .reset_index()
        .sort_values("avg_clv", ascending=False)
    )
    by_segment = [
        {"segment": r["segment"], "avg_clv": round(float(r["avg_clv"]), 2), "customers": int(r["customers"])}
        for _, r in by_seg.iterrows()
    ]

    by_reg = (
        df.groupby("region")
        .agg(avg_clv=("total_estimated_clv", "mean"), total_clv=("total_estimated_clv", "sum"), customers=("customer_id", "count"))
        .reset_index()
        .sort_values("avg_clv", ascending=False)
    )
    by_region = [
        {
            "region": r["region"],
            "avg_clv": round(float(r["avg_clv"]), 2),
            "total_clv": round(float(r["total_clv"]), 2),
            "customers": int(r["customers"]),
        }
        for _, r in by_reg.iterrows()
    ]

    trend_df = (
        df.groupby("registration_month")
        .agg(avg_clv=("total_estimated_clv", "mean"), historical=("historical_value", "mean"))
        .reset_index()
        .sort_values("registration_month")
        .tail(12)
    )
    trends = [
        {
            "month": r["registration_month"],
            "avg_clv": round(float(r["avg_clv"]), 2),
            "avg_historical": round(float(r["historical"]), 2),
        }
        for _, r in trend_df.iterrows()
    ]

    return {
        "best_model": best_model_name or rows[0][0].model_name,
        "model_comparisons": model_comparisons or [],
        "summary": {
            "avg_historical_value": avg_hist,
            "avg_predicted_future_value": avg_fut,
            "avg_total_clv": avg_tot,
            "total_projected_12m_value": total_fut,
            "high_value_customers": high_cnt,
        },
        "distribution": dist,
        "by_segment": by_segment,
        "by_region": by_region,
        "trends": trends,
        "customers": customers_out,
        "limitations": (
            "CLV estimates are statistical projections derived from historical purchase frequency, "
            "recency, and order value. They represent expected value ranges, not guaranteed future revenue."
        ),
    }
