from fastapi import APIRouter

from app.api.v1 import analytics, auth, customers, imports, reports, users

api_router = APIRouter()


@api_router.get("/health", tags=["Health"])
def health_check():
    return {"status": "ok", "service": "InsightCRM API"}


api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(customers.router)
api_router.include_router(analytics.router)
api_router.include_router(reports.router)
api_router.include_router(imports.router)
