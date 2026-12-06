import io
import json
import os
import sys
import pytest
from fastapi.testclient import TestClient

os.environ["DATABASE_URL"] = "sqlite:///./test_insightcrm.db"
os.environ["AUTO_SEED_DEMO"] = "true"

from app.main import app  # noqa: E402
from app.database.base import Base  # noqa: E402
from app.database.session import engine, SessionLocal  # noqa: E402
from app.database.seed import seed_demo_data  # noqa: E402


@pytest.fixture(scope="module")
def client():
    if os.path.exists("./test_insightcrm.db"):
        os.remove("./test_insightcrm.db")
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_demo_data(db)
    finally:
        db.close()

    with TestClient(app) as c:
        yield c

    engine.dispose()
    if os.path.exists("./test_insightcrm.db"):
        try:
            os.remove("./test_insightcrm.db")
        except PermissionError:
            pass


def _login(client: TestClient, email: str, password: str = "InsightDemo123!") -> str:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def test_health(client: TestClient):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_register_login_and_password_reset(client: TestClient):
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Test Founder",
            "email": "founder@testcorp.example",
            "password": "StrongPassword123!",
            "organization_name": "TestCorp Analytics",
            "industry": "FinTech",
        },
    )
    assert reg.status_code == 201, reg.text
    data = reg.json()
    assert data["user"]["role"] == "org_admin"
    assert data["access_token"]

    # Duplicate email rejected
    dup = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Test Founder",
            "email": "founder@testcorp.example",
            "password": "StrongPassword123!",
            "organization_name": "Another Org",
        },
    )
    assert dup.status_code == 400

    # Forgot & reset password
    fp = client.post("/api/v1/auth/forgot-password", json={"email": "founder@testcorp.example"})
    assert fp.status_code == 200
    reset_tok = fp.json()["reset_token_preview"]
    assert reset_tok

    rp = client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_tok, "new_password": "NewPassword456!"},
    )
    assert rp.status_code == 200

    # Login with new password
    tok = _login(client, "founder@testcorp.example", "NewPassword456!")
    assert tok


def test_role_permissions_and_org_isolation(client: TestClient):
    viewer_tok = _login(client, "viewer@insightcrm.demo")
    admin_tok = _login(client, "admin@insightcrm.demo")
    nexus_tok = _login(client, "nexus@insightcrm.demo")

    # Viewer cannot create customer or view users list
    res_cust = client.post(
        "/api/v1/customers",
        headers={"Authorization": f"Bearer {viewer_tok}"},
        json={
            "first_name": "Blocked",
            "last_name": "User",
            "email": "blocked@example.com",
        },
    )
    assert res_cust.status_code == 403

    res_users = client.get("/api/v1/users", headers={"Authorization": f"Bearer {viewer_tok}"})
    assert res_users.status_code == 403

    # Admin sees 500 demo customers; Nexus isolated org sees only 5
    acme_list = client.get("/api/v1/customers", headers={"Authorization": f"Bearer {admin_tok}"})
    assert acme_list.status_code == 200
    assert acme_list.json()["total"] == 500

    nexus_list = client.get("/api/v1/customers", headers={"Authorization": f"Bearer {nexus_tok}"})
    assert nexus_list.status_code == 200
    assert nexus_list.json()["total"] == 5

    # Cross-org access attempt is forbidden
    cross = client.get(
        "/api/v1/customers?organization_id=1",
        headers={"Authorization": f"Bearer {nexus_tok}"},
    )
    assert cross.status_code == 403

    # Nexus cannot fetch an Acme customer by ID
    acme_first_id = acme_list.json()["items"][0]["id"]
    cross_cust = client.get(
        f"/api/v1/customers/{acme_first_id}",
        headers={"Authorization": f"Bearer {nexus_tok}"},
    )
    assert cross_cust.status_code == 404


def test_customer_crud_and_export(client: TestClient):
    admin_tok = _login(client, "admin@insightcrm.demo")
    headers = {"Authorization": f"Bearer {admin_tok}"}

    created = client.post(
        "/api/v1/customers",
        headers=headers,
        json={
            "first_name": "Laya",
            "last_name": "Arun",
            "email": "laya.arun@enterprise.example",
            "company_name": "Laya Tech",
            "industry": "SaaS & Cloud",
            "location": "San Francisco, USA",
            "region": "North America",
        },
    )
    assert created.status_code == 201, created.text
    cid = created.json()["id"]

    prof = client.get(f"/api/v1/customers/{cid}", headers=headers)
    assert prof.status_code == 200
    assert prof.json()["customer"]["email"] == "laya.arun@enterprise.example"

    upd = client.put(
        f"/api/v1/customers/{cid}",
        headers=headers,
        json={"status": "at_risk"},
    )
    assert upd.status_code == 200
    assert upd.json()["status"] == "at_risk"

    exp = client.get("/api/v1/customers/export/csv", headers=headers)
    assert exp.status_code == 200
    assert "text/csv" in exp.headers["content-type"]

    deleted = client.delete(f"/api/v1/customers/{cid}", headers=headers)
    assert deleted.status_code == 200


def test_dashboard_segmentation_revenue_retention(client: TestClient):
    tok = _login(client, "analyst@insightcrm.demo")
    headers = {"Authorization": f"Bearer {tok}"}

    dash = client.get("/api/v1/dashboard/overview?range_days=90", headers=headers)
    assert dash.status_code == 200
    djson = dash.json()
    assert len(djson["kpis"]) == 8
    assert len(djson["charts"]["revenue_trends"]) > 0
    assert len(djson["charts"]["geographic_distribution"]) > 0

    seg = client.get("/api/v1/segmentation", headers=headers)
    assert seg.status_code == 200
    assert seg.json()["processed"] == 500
    assert len(seg.json()["summary"]) >= 3

    rev = client.get("/api/v1/revenue/analytics?granularity=monthly", headers=headers)
    assert rev.status_code == 200
    m = rev.json()["metrics"]
    assert m["gross_revenue"] >= m["net_revenue"]
    assert m["total_orders"] >= 1500

    ret = client.get("/api/v1/retention/analytics", headers=headers)
    assert ret.status_code == 200
    assert len(ret.json()["cohorts"]) > 0


def test_ml_churn_clv_and_insights(client: TestClient):
    tok = _login(client, "analyst@insightcrm.demo")
    headers = {"Authorization": f"Bearer {tok}"}

    churn = client.get("/api/v1/churn/dashboard", headers=headers)
    assert churn.status_code == 200
    cjson = churn.json()
    assert len(cjson["model_comparisons"]) == 3
    assert cjson["risk_summary"]["total_scored"] == 500

    first_cid = cjson["customers"][0]["customer_id"]
    single = client.get(f"/api/v1/churn/predict/{first_cid}", headers=headers)
    assert single.status_code == 200
    assert 0.0 <= single.json()["churn_probability"] <= 1.0

    clv = client.get("/api/v1/clv/dashboard", headers=headers)
    assert clv.status_code == 200
    assert len(clv.json()["model_comparisons"]) == 3
    assert clv.json()["summary"]["avg_total_clv"] > 0

    insights = client.get("/api/v1/insights", headers=headers)
    assert insights.status_code == 200
    items = insights.json()["items"]
    assert len(items) >= 4
    rev_res = client.post(f"/api/v1/insights/{items[0]['id']}/review?reviewed=true", headers=headers)
    assert rev_res.status_code == 200
    assert rev_res.json()["is_reviewed"] is True


def test_reports_export_pdf_xlsx_csv(client: TestClient):
    tok = _login(client, "manager@insightcrm.demo")
    headers = {"Authorization": f"Bearer {tok}"}

    for fmt, expected_ct in [
        ("pdf", "application/pdf"),
        ("xlsx", "spreadsheetml"),
        ("csv", "text/csv"),
    ]:
        res = client.post(
            "/api/v1/reports/export",
            headers=headers,
            json={"report_type": "Revenue Report", "format": fmt, "range_days": 365},
        )
        assert res.status_code == 200, res.text
        assert expected_ct in res.headers["content-type"]
        assert len(res.content) > 100


def test_data_import_and_api_key(client: TestClient):
    tok = _login(client, "admin@insightcrm.demo")
    headers = {"Authorization": f"Bearer {tok}"}

    csv_content = (
        "first_name,last_name,email,company_name,region\n"
        "Valid,Importer,valid.importer@example.com,Import Co,Europe\n"
        "Bad,,invalid-email,Broken Co,Europe\n"
    ).encode("utf-8")

    prev = client.post(
        "/api/v1/imports/preview",
        headers=headers,
        files={"file": ("customers.csv", io.BytesIO(csv_content), "text/csv")},
        data={"import_type": "customers"},
    )
    assert prev.status_code == 200
    assert prev.json()["total_rows"] == 2

    mapping = prev.json()["suggested_mapping"]
    exe = client.post(
        "/api/v1/imports/execute",
        headers=headers,
        files={"file": ("customers.csv", io.BytesIO(csv_content), "text/csv")},
        data={"import_type": "customers", "mapping_json": json.dumps(mapping)},
    )
    assert exe.status_code == 200
    assert exe.json()["successful_records"] == 1
    assert exe.json()["failed_records"] == 1

    # API key creation and external ingestion
    key_res = client.post(
        "/api/v1/integrations/api-keys",
        headers=headers,
        json={"name": "CRM Sync"},
    )
    assert key_res.status_code == 200
    secret = key_res.json()["secret_key"]

    ext_res = client.post(
        "/api/v1/external/customers",
        headers={"X-API-Key": secret},
        json={
            "first_name": "Webhook",
            "last_name": "Lead",
            "email": "webhook.lead@example.com",
        },
    )
    assert ext_res.status_code == 200
    assert ext_res.json()["status"] == "ingested"
