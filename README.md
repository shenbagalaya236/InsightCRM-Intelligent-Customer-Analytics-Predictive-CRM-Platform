# InsightCRM

**Turn Customer Data Into Business Decisions.**

InsightCRM is an enterprise Customer Analytics & Reporting SaaS platform built with React, TypeScript, Tailwind CSS, Recharts, FastAPI, PostgreSQL, SQLAlchemy, Pandas, Scikit-learn, ReportLab, and OpenPyXL.

## Project Structure

```
insightcrm/
├── backend/
│   ├── app/
│   │   ├── api/v1/          # FastAPI routes (auth, users, customers, analytics, reports, imports)
│   │   ├── analytics/       # Pandas RFM segmentation, dashboard KPIs, revenue, cohorts, AI insights
│   │   ├── core/            # Settings, JWT & bcrypt security, Celery configuration
│   │   ├── database/        # SQLAlchemy session, Base, reproducible demo seeder
│   │   ├── middleware/      # Security headers & rate limiting
│   │   ├── ml/              # Scikit-learn Churn Prediction & CLV Regression pipelines
│   │   ├── models/          # Multi-tenant PostgreSQL models scoped by organization_id
│   │   ├── schemas/         # Pydantic v2 request/response schemas
│   │   ├── services/        # ReportLab PDF, OpenPyXL Excel, CSV/XLSX import services
│   │   └── tests/           # Pytest end-to-end API, RBAC, ML, and export tests
│   └── requirements.txt
├── frontend/
│   └── src/
│       ├── components/ui/   # Enterprise UI primitives
│       ├── layouts/         # Sidebar + Header SaaS layout
│       ├── pages/           # All 13 modules (Dashboard, Customers, RFM, Revenue, Retention/Churn, CLV, Insights, Reports, Import, Users, Settings)
│       ├── services/        # Axios client with JWT interceptor
│       ├── store/           # Zustand authentication state
│       └── utils/           # Currency/date/number formatters
├── docs/
│   ├── ARCHITECTURE.md
│   └── DEPLOYMENT.md
└── render.yaml              # Render Blueprint (PostgreSQL + Unified Web Service)
```

## Demo Credentials (Synthetic Demonstration Data)

When `AUTO_SEED_DEMO=true`, the backend automatically seeds **500 synthetic customers, 20 companies, 100 products, and 1,500+ historical transactions**:

| Role | Email | Password |
|---|---|---|
| Super Admin | `superadmin@insightcrm.demo` | `InsightDemo123!` |
| Organization Admin | `admin@insightcrm.demo` | `InsightDemo123!` |
| Manager | `manager@insightcrm.demo` | `InsightDemo123!` |
| Analyst | `analyst@insightcrm.demo` | `InsightDemo123!` |
| Viewer | `viewer@insightcrm.demo` | `InsightDemo123!` |
| Isolated Second Org | `nexus@insightcrm.demo` | `InsightDemo123!` |

## Local Development

### Backend
```bash
cd backend
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

### Running Tests
```bash
cd backend
.venv\Scripts\python.exe -m pytest -v app/tests/test_insightcrm.py
```
