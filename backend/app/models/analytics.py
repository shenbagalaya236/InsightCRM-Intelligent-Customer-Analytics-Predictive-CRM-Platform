from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text

from app.database.session import Base


class CustomerSegment(Base):
    __tablename__ = "customer_segments"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    recency_days = Column(Integer, nullable=False)
    frequency_count = Column(Integer, nullable=False)
    monetary_value = Column(Float, nullable=False)
    r_score = Column(Integer, nullable=False)
    f_score = Column(Integer, nullable=False)
    m_score = Column(Integer, nullable=False)
    rfm_score = Column(String(10), nullable=False)
    segment_name = Column(String(80), nullable=False, index=True)
    explanation = Column(Text, nullable=False)
    calculated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


class ChurnPrediction(Base):
    __tablename__ = "churn_predictions"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    model_name = Column(String(80), nullable=False)
    churn_probability = Column(Float, nullable=False)
    risk_level = Column(String(30), nullable=False, index=True)
    predicted_churn = Column(Boolean, default=False, nullable=False)
    confirmed_churn = Column(Boolean, default=False, nullable=False)
    top_factors_json = Column(Text, default="[]")
    recommendations_json = Column(Text, default="[]")
    predicted_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


class CLVPrediction(Base):
    __tablename__ = "clv_predictions"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    model_name = Column(String(80), nullable=False)
    historical_value = Column(Float, nullable=False)
    predicted_future_value = Column(Float, nullable=False)
    total_estimated_clv = Column(Float, nullable=False)
    expected_orders_next_12m = Column(Float, default=0.0)
    value_tier = Column(String(30), nullable=False, index=True)
    high_value_probability = Column(Float, default=0.0)
    predicted_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


class Insight(Base):
    __tablename__ = "insights"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    category = Column(String(80), nullable=False, index=True)
    importance = Column(String(30), default="medium", nullable=False, index=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)
    recommendation = Column(Text, nullable=False)
    supporting_metrics_json = Column(Text, default="{}")
    date_range_label = Column(String(80), default="Last 90 days")
    is_reviewed = Column(Boolean, default=False, nullable=False)
    reviewed_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
