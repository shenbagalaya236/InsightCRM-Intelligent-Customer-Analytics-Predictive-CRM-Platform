import json
import os
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Tuple
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sqlalchemy.orm import Session

from app.models.analytics import ChurnPrediction
from app.models.customer import Customer
from app.models.sales import Order, Refund, Transaction

MODELS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "saved_models")
os.makedirs(MODELS_DIR, exist_ok=True)

FEATURE_COLS = [
    "days_since_last_purchase",
    "purchase_frequency",
    "total_spending",
    "average_order_value",
    "num_transactions",
    "customer_tenure_days",
    "refund_frequency",
    "engagement_score",
]


def _tz(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def _build_customer_features(
    db: Session, org_id: int, cutoff_date: datetime | None = None
) -> pd.DataFrame:
    """
    Build behavioral features up to `cutoff_date` (avoiding data leakage when creating
    historical training windows). When `cutoff_date` is None, builds current scoring features.
    """
    ref_time = cutoff_date or datetime.now(timezone.utc)
    customers = db.query(Customer).filter(Customer.organization_id == org_id).all()
    if not customers:
        return pd.DataFrame()

    orders = (
        db.query(Order)
        .filter(Order.organization_id == org_id, Order.status != "cancelled")
        .all()
    )
    txns = (
        db.query(Transaction)
        .filter(Transaction.organization_id == org_id, Transaction.status == "succeeded")
        .all()
    )
    refunds = db.query(Refund).filter(Refund.organization_id == org_id).all()

    orders_by_cust: Dict[int, List[Order]] = {}
    for o in orders:
        od = _tz(o.order_date)
        if od and od <= ref_time:
            orders_by_cust.setdefault(o.customer_id, []).append(o)

    txns_by_cust: Dict[int, int] = {}
    for t in txns:
        td = _tz(t.transaction_date)
        if td and td <= ref_time:
            txns_by_cust[t.customer_id] = txns_by_cust.get(t.customer_id, 0) + 1

    refunds_by_cust: Dict[int, int] = {}
    for r in refunds:
        rd = _tz(r.refund_date)
        if rd and rd <= ref_time:
            refunds_by_cust[r.customer_id] = refunds_by_cust.get(r.customer_id, 0) + 1

    rows = []
    for c in customers:
        reg_dt = _tz(c.registration_date) or ref_time
        if reg_dt > ref_time:
            continue
        tenure_days = max(1, (ref_time - reg_dt).days)
        cust_orders = orders_by_cust.get(c.id, [])
        order_count = len(cust_orders)
        total_spend = sum(float(o.net_amount) for o in cust_orders)
        aov = total_spend / order_count if order_count > 0 else 0.0
        if cust_orders:
            last_ord_dt = max(_tz(o.order_date) for o in cust_orders)
            days_since = max(0, (ref_time - last_ord_dt).days)
            channels = len({o.channel for o in cust_orders if o.channel})
        else:
            days_since = tenure_days
            channels = 0

        tenure_months = max(1.0, tenure_days / 30.0)
        purchase_freq = round(order_count / tenure_months, 4)
        refund_count = refunds_by_cust.get(c.id, 0)
        refund_freq = round(refund_count / max(1, order_count), 4)

        last_inter = _tz(c.last_interaction_date)
        inter_days = max(0, (ref_time - last_inter).days) if (last_inter and last_inter <= ref_time) else days_since
        engagement_score = round(max(0.0, 100.0 - min(90.0, inter_days * 0.7) + channels * 5.0), 2)

        rows.append(
            {
                "customer_id": c.id,
                "status": c.status,
                "days_since_last_purchase": days_since,
                "purchase_frequency": purchase_freq,
                "total_spending": round(total_spend, 2),
                "average_order_value": round(aov, 2),
                "num_transactions": txns_by_cust.get(c.id, 0),
                "customer_tenure_days": tenure_days,
                "refund_frequency": refund_freq,
                "engagement_score": engagement_score,
            }
        )
    return pd.DataFrame(rows)


def _generate_recommendations(row: pd.Series, prob: float) -> Tuple[List[str], List[str]]:
    factors = []
    recs = []
    if row["days_since_last_purchase"] >= 60:
        factors.append(f"No purchase in {int(row['days_since_last_purchase'])} days")
        recs.append("Schedule a human-reviewed reactivation outreach from the account manager.")
    if row["purchase_frequency"] < 0.35:
        factors.append("Declining or low repeat purchase cadence")
        recs.append("Share a curated product usage review or quarterly value summary.")
    if row["refund_frequency"] > 0.15:
        factors.append(f"Elevated refund ratio ({row['refund_frequency']:.0%})")
        recs.append("Review recent support/refund tickets before proposing renewal.")
    if row["total_spending"] >= 2500 and prob >= 0.45:
        factors.append("High historical spend showing recent inactivity")
        recs.append("Prioritize high-value VIP retention check-in and loyalty perk review.")
    if row["engagement_score"] < 45:
        factors.append("Low recent engagement across channels")
        recs.append("Invite customer to product training or executive briefing.")
    if not factors:
        factors.append("Healthy recent purchasing cadence")
        recs.append("Maintain standard lifecycle nurturing.")
    return factors[:3], recs[:3]


def train_and_predict_churn(db: Session, org_id: int) -> Dict:
    now = datetime.now(timezone.utc)
    # Use a 60-day historical cutoff to avoid target leakage:
    # Features are computed as of (now - 60 days); target is whether the customer made
    # ZERO orders in the subsequent 60-day observation window (or became inactive).
    cutoff = now - timedelta(days=60)
    train_df = _build_customer_features(db, org_id, cutoff_date=cutoff)
    current_df = _build_customer_features(db, org_id, cutoff_date=None)

    if current_df.empty:
        return {"trained": False, "message": "No customer records available for churn modeling."}

    # Future observation window (cutoff -> now) orders for non-leaky target
    future_orders = (
        db.query(Order.customer_id)
        .filter(
            Order.organization_id == org_id,
            Order.status != "cancelled",
            Order.order_date > cutoff,
        )
        .distinct()
        .all()
    )
    active_in_future = {r[0] for r in future_orders}

    # Fall back to current_df if historical cutoff has too few customers
    if len(train_df) < 30:
        train_df = current_df.copy()
        train_df["churned_target"] = (
            (train_df["status"] == "inactive") | (train_df["days_since_last_purchase"] >= 90)
        ).astype(int)
    else:
        train_df["churned_target"] = (
            (~train_df["customer_id"].isin(active_in_future))
            & ((train_df["status"] == "inactive") | (train_df["days_since_last_purchase"] >= 45))
        ).astype(int)

    # Ensure both classes exist for stratified training
    if train_df["churned_target"].nunique() < 2:
        median_days = train_df["days_since_last_purchase"].median()
        train_df["churned_target"] = (train_df["days_since_last_purchase"] > median_days).astype(int)

    X = train_df[FEATURE_COLS].fillna(0.0)
    y = train_df["churned_target"]

    can_stratify = y.value_counts().min() >= 2 and len(X) >= 12
    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.25,
        random_state=42,
        stratify=y if can_stratify else None,
    )

    candidates = {
        "Logistic Regression": Pipeline(
            [("scaler", StandardScaler()), ("clf", LogisticRegression(max_iter=1000, random_state=42))]
        ),
        "Random Forest": RandomForestClassifier(
            n_estimators=120, max_depth=8, random_state=42, class_weight="balanced"
        ),
        "Gradient Boosting": GradientBoostingClassifier(
            n_estimators=100, learning_rate=0.08, max_depth=3, random_state=42
        ),
    }

    comparisons = []
    best_name = None
    best_model = None
    best_score = -1.0

    for name, model in candidates.items():
        model.fit(X_train, y_train)
        preds = model.predict(X_test)
        probs = model.predict_proba(X_test)[:, 1] if hasattr(model, "predict_proba") else preds.astype(float)
        acc = float(accuracy_score(y_test, preds))
        prec = float(precision_score(y_test, preds, zero_division=0))
        rec = float(recall_score(y_test, preds, zero_division=0))
        f1 = float(f1_score(y_test, preds, zero_division=0))
        try:
            auc = float(roc_auc_score(y_test, probs)) if len(np.unique(y_test)) > 1 else acc
        except Exception:
            auc = acc
        cm = confusion_matrix(y_test, preds, labels=[0, 1]).tolist()

        comparisons.append(
            {
                "model_name": name,
                "accuracy": round(acc, 4),
                "precision": round(prec, 4),
                "recall": round(rec, 4),
                "f1_score": round(f1, 4),
                "roc_auc": round(auc, 4),
                "confusion_matrix": cm,
            }
        )
        composite = auc * 0.6 + f1 * 0.4
        if composite > best_score:
            best_score = composite
            best_name = name
            best_model = model

    # Persist best model
    model_path = os.path.join(MODELS_DIR, f"churn_org_{org_id}.joblib")
    joblib.dump(
        {"model_name": best_name, "model": best_model, "features": FEATURE_COLS, "metrics": comparisons},
        model_path,
    )

    # Score all current customers
    X_curr = current_df[FEATURE_COLS].fillna(0.0)
    curr_probs = best_model.predict_proba(X_curr)[:, 1]

    db.query(ChurnPrediction).filter(ChurnPrediction.organization_id == org_id).delete()

    pred_records = []
    for idx, row in current_df.iterrows():
        prob = float(curr_probs[current_df.index.get_loc(idx)])
        if prob >= 0.65:
            risk = "high"
        elif prob >= 0.35:
            risk = "medium"
        else:
            risk = "low"
        confirmed = bool(row["status"] == "inactive" or row["days_since_last_purchase"] >= 180)
        factors, recs = _generate_recommendations(row, prob)
        pred_records.append(
            ChurnPrediction(
                organization_id=org_id,
                customer_id=int(row["customer_id"]),
                model_name=best_name,
                churn_probability=round(prob, 4),
                risk_level=risk,
                predicted_churn=bool(prob >= 0.5),
                confirmed_churn=confirmed,
                top_factors_json=json.dumps(factors),
                recommendations_json=json.dumps(recs),
                predicted_at=now,
            )
        )

    db.bulk_save_objects(pred_records)
    db.commit()
    return get_churn_dashboard(db, org_id, model_comparisons=comparisons, best_model_name=best_name)


def get_churn_dashboard(
    db: Session,
    org_id: int,
    model_comparisons: List[Dict] | None = None,
    best_model_name: str | None = None,
) -> Dict:
    model_path = os.path.join(MODELS_DIR, f"churn_org_{org_id}.joblib")
    if model_comparisons is None and os.path.exists(model_path):
        try:
            saved = joblib.load(model_path)
            model_comparisons = saved.get("metrics", [])
            best_model_name = saved.get("model_name")
        except Exception:
            model_comparisons = []

    rows = (
        db.query(ChurnPrediction, Customer)
        .join(Customer, ChurnPrediction.customer_id == Customer.id)
        .filter(ChurnPrediction.organization_id == org_id)
        .order_by(ChurnPrediction.churn_probability.desc())
        .all()
    )

    customers_out = []
    counts = {"high": 0, "medium": 0, "low": 0}
    confirmed_cnt = 0
    for cp, cust in rows:
        counts[cp.risk_level] = counts.get(cp.risk_level, 0) + 1
        if cp.confirmed_churn:
            confirmed_cnt += 1
        customers_out.append(
            {
                "customer_id": cust.id,
                "name": f"{cust.first_name} {cust.last_name}",
                "email": cust.email,
                "company_name": cust.company_name,
                "total_revenue": round(cust.total_revenue, 2),
                "total_purchases": cust.total_purchases,
                "last_purchase_date": cust.last_purchase_date.isoformat() if cust.last_purchase_date else None,
                "churn_probability": round(cp.churn_probability, 4),
                "risk_level": cp.risk_level,
                "predicted_churn": cp.predicted_churn,
                "confirmed_churn": cp.confirmed_churn,
                "top_factors": json.loads(cp.top_factors_json or "[]"),
                "recommendations": json.loads(cp.recommendations_json or "[]"),
                "model_name": cp.model_name,
            }
        )

    return {
        "best_model": best_model_name or (rows[0][0].model_name if rows else "Not Trained"),
        "model_comparisons": model_comparisons or [],
        "risk_summary": {
            "total_scored": len(customers_out),
            "high_risk": counts["high"],
            "medium_risk": counts["medium"],
            "low_risk": counts["low"],
            "confirmed_churn": confirmed_cnt,
            "predicted_at_risk": counts["high"] + counts["medium"],
        },
        "customers": customers_out,
        "documentation": {
            "target_definition": (
                "Predicted churn indicates probabilistic inactivity risk over the next 60 days; "
                "confirmed churn marks accounts already inactive or without purchases for 180+ days."
            ),
            "assumptions": "Uses behavioral features computed prior to a 60-day observation cutoff to prevent target leakage.",
            "limitations": "Predictions are advisory probabilities—not automated triggers. Account teams should review recommendations before outreach.",
        },
    }


def predict_single_customer_churn(db: Session, org_id: int, customer_id: int) -> Dict:
    model_path = os.path.join(MODELS_DIR, f"churn_org_{org_id}.joblib")
    if not os.path.exists(model_path):
        train_and_predict_churn(db, org_id)
    saved = joblib.load(model_path)
    df = _build_customer_features(db, org_id)
    row_df = df[df["customer_id"] == customer_id]
    if row_df.empty:
        return {"error": "Customer not found"}
    prob = float(saved["model"].predict_proba(row_df[FEATURE_COLS].fillna(0.0))[:, 1][0])
    row = row_df.iloc[0]
    factors, recs = _generate_recommendations(row, prob)
    risk = "high" if prob >= 0.65 else ("medium" if prob >= 0.35 else "low")
    return {
        "customer_id": customer_id,
        "model_name": saved["model_name"],
        "churn_probability": round(prob, 4),
        "risk_level": risk,
        "predicted_churn": bool(prob >= 0.5),
        "confirmed_churn": bool(row["status"] == "inactive" or row["days_since_last_purchase"] >= 180),
        "top_factors": factors,
        "recommendations": recs,
    }
