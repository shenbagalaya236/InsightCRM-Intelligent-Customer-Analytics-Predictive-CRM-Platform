# InsightCRM Architecture & Database ER Diagram

## System Architecture

- **Frontend**: React 18 + TypeScript + Vite + Tailwind CSS + Recharts + Framer Motion + Zustand.
- **API Layer**: FastAPI with JWT Bearer authentication, `X-API-Key` external ingestion auth, rate limiting (`slowapi`), and strict `organization_id` tenant isolation.
- **Analytics & ML**:
  - **RFM Segmentation**: Pandas quintile scoring across Recency, Frequency, Monetary into 10 actionable customer segments with human-readable explanations.
  - **Churn Prediction**: Stratified train/test split with leakage-free 60-day cutoff comparing Logistic Regression, Random Forest, and Gradient Boosting.
  - **CLV Prediction**: Regression benchmark (Linear, Random Forest, Gradient Boosting) evaluated with MAE, RMSE, and R².
  - **AI Insights**: Deterministic Python metrics engine generating prioritized insights without exposing customer PII.
- **Exports**: ReportLab PDF briefings, OpenPyXL multi-sheet Excel workbooks, and streaming CSVs.

## Database ER Diagram

```mermaid
erDiagram
    organizations ||--o{ users : "has"
    organizations ||--o{ companies : "owns"
    organizations ||--o{ customers : "owns"
    organizations ||--o{ products : "owns"
    companies ||--o{ customers : "employs"
    customers ||--o{ orders : "places"
    orders ||--o{ order_items : "contains"
    products ||--o{ order_items : "referenced_in"
    orders ||--o{ transactions : "paid_via"
    orders ||--o{ refunds : "refunded_by"
    customers ||--o{ customer_segments : "classified_in"
    customers ||--o{ churn_predictions : "scored_by"
    customers ||--o{ clv_predictions : "estimated_by"
    organizations ||--o{ insights : "generates"
    organizations ||--o{ reports : "stores"
    organizations ||--o{ imports : "tracks"
    organizations ||--o{ audit_logs : "audits"
```
