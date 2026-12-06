# Deploying InsightCRM to Render

InsightCRM includes a ready-to-use `render.yaml` Blueprint at the repository root that provisions:
1. **Managed PostgreSQL** (`insightcrm-db`, free plan)
2. **Unified Web Service** (`insightcrm`, Python runtime with Node build step) that builds `frontend/dist`, serves the React SPA, and runs FastAPI under `/api/v1/*`.

## Steps to Deploy via Render Blueprint

1. Push the `insightcrm` repository to GitHub or GitLab.
2. In the [Render Dashboard](https://dashboard.render.com/), click **New +** → **Blueprint**.
3. Connect your GitHub/GitLab repository and select the branch containing `render.yaml`.
4. Render automatically detects `render.yaml`, creates `insightcrm-db` and `insightcrm`, generates `SECRET_KEY`, injects `DATABASE_URL`, builds both backend & frontend, and starts the live app.
5. Verify `/api/v1/health` returns `{"status": "ok"}` and log in using the demo credentials on the login page.

## Alternative Split Deployment (Vercel + Render + Neon/Supabase)
- **Backend (Render)**: Root directory `backend`, Build `pip install -r requirements.txt`, Start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, set `SERVE_FRONTEND=false`, `DATABASE_URL=<Neon/Supabase PostgreSQL URI>`, `CORS_ORIGINS=https://your-vercel-domain.vercel.app`.
- **Frontend (Vercel)**: Root directory `frontend`, Build `npm run build`, Output `dist`, set `VITE_API_URL=https://your-render-api.onrender.com/api/v1`.
