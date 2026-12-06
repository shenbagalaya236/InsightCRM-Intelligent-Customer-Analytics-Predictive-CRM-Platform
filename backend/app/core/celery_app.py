from celery import Celery
from app.core.config import settings

celery_app = Celery(
    "insightcrm",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
)


@celery_app.task(name="insightcrm.recompute_org_analytics")
def recompute_org_analytics(org_id: int):
    from app.database.session import SessionLocal
    from app.analytics.rfm import run_rfm_segmentation
    from app.analytics.insights_engine import generate_ai_insights
    from app.ml.churn import train_and_predict_churn
    from app.ml.clv import train_and_predict_clv

    db = SessionLocal()
    try:
        run_rfm_segmentation(db, org_id)
        train_and_predict_churn(db, org_id)
        train_and_predict_clv(db, org_id)
        generate_ai_insights(db, org_id)
        return {"status": "completed", "organization_id": org_id}
    finally:
        db.close()
