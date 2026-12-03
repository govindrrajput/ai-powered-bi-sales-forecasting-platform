# System Architecture

## 1. Architectural Style
The platform uses a **Modular Monolithic Architecture**. Every business domain lives in a self-contained Django app (`backend/apps/<module>`) with well-defined service boundaries, while computationally decoupled machine learning algorithms live in `backend/ml_engine/`.

## 2. System Layers

| Layer | Technology | Responsibilities |
|---|---|---|
| **Presentation** | React.js, Vite, Tailwind CSS, Recharts, Lucide React | SPA dashboard, role-aware navigation, forms, charts, exports |
| **API Gateway / REST** | Django REST Framework, SimpleJWT, `drf-spectacular` | `/api/v1/` routing, JWT validation, RBAC enforcement, OpenAPI docs, throttling |
| **Business Logic** | Django Service Layer (`services.py`, `selectors.py`) | Atomic transactions, cross-module coordination, tenant isolation, audit logging |
| **Data Persistence** | PostgreSQL + Django ORM | Normalized tables, UUID PKs, `DecimalField` money columns, check/unique constraints |
| **Analytics** | Pandas, NumPy | Revenue/margin computation, cohort/repeat customer metrics, date comparisons |
| **Machine Learning** | `ml_engine/` (Scikit-learn, Statsmodels, Pandas, NumPy) | Resampling, lag/calendar features, chronological splits, 5-model benchmark, forecasts |
| **Background Workers** | Celery + Redis + Celery Beat | Async ML runs, low-stock scans, order/summary emails, heavy report exports |
| **Infrastructure** | Docker, Docker Compose, Nginx | Reproducible environments, health checks, static/media serving |

## 3. Multi-Tenancy & RBAC Model
- Every tenant-owned record carries an `organization_id` foreign key.
- All query selectors filter strictly by the authenticated user's active `organization_id`.
- `Super Admin` is the sole cross-tenant administrative role; `Company Admin`, `Manager`, `Employee`, and `Business Analyst` are strictly confined to their organization.
- Every sensitive mutation (user role updates, stock adjustments, order state transitions, ML runs) writes an immutable `AuditLog` entry.

## 4. Machine Learning Workflow
1. Extract historical confirmed/completed `OrderItem` & `Order` data from PostgreSQL.
2. Aggregate into continuous daily or monthly series; fill missing calendar periods explicitly.
3. Enforce minimum sample threshold; return a structured fallback message if insufficient data exists.
4. Apply chronological train / validation / test splits (zero future leakage).
5. Train and evaluate: Moving Average Baseline, Linear Regression, Random Forest, ARIMA, SARIMA.
6. Score using MAE, RMSE, and zero-safe MAPE.
7. Persist `MLModel`, `ForecastRun`, and `Forecast` horizon points (30, 60, 90 days) with confidence bounds.
