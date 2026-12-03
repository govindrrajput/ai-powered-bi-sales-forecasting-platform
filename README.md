# AI-Powered Business Intelligence & Sales Forecasting Platform

A production-oriented, multi-tenant SaaS **Business Intelligence, Operations Management, and AI/ML Sales Forecasting** platform built with **Django REST Framework**, **PostgreSQL**, **Celery & Redis**, **Pandas / Scikit-learn / Statsmodels**, and **React + Vite + Tailwind CSS**.

---

## Core Capabilities

1. **Multi-Tenant Auth & RBAC (`apps.accounts`, `apps.organizations`, `apps.audit`)**
   - Email-based JWT authentication with token rotation & blacklisting, password reset, and profile management.
   - Five canonical roles (`Super Admin`, `Company Admin`, `Manager`, `Employee`, `Business Analyst`) with strict organization-level data isolation and immutable `AuditLog` tracking.
2. **Operations & ERP Modules (`apps.catalog`, `apps.inventory`, `apps.customers`, `apps.suppliers`, `apps.orders`)**
   - Categories & SKUs, row-locked atomic inventory & immutable `StockMovement` ledger, low-stock alerts, inventory valuation.
   - Customer CRM with lifetime spend, repeat-buyer tracking, and automated segmentation.
   - Suppliers, supplier-product links, and purchase records (auto stock-in).
   - Multi-item orders with server-computed discounts/taxes, atomic stock deduction/restoration, partial/full payments, and ReportLab PDF invoices.
3. **Business Intelligence & Reports (`apps.analytics`, `apps.reports`)**
   - Executive Dashboard (`/api/v1/dashboard/summary/`), daily/weekly/monthly/yearly sales, revenue & profit margin analysis (snapshotted `unit_cost`), category/product rankings, customer buying patterns, and period comparisons.
   - One-click **CSV**, **Excel (`.xlsx`)**, and **PDF** report exports (`sales`, `revenue`, `inventory`, `customers`, `forecasting`).
4. **AI/ML Sales Forecasting (`ml_engine`, `apps.forecasting`)**
   - Leak-free chronological train/validation/test pipeline evaluating **Moving Average Baseline**, **Linear Regression**, **Random Forest**, **ARIMA**, and **SARIMA** using **MAE**, **RMSE**, and zero-safe **MAPE**.
   - 30, 60, and 90-day forecasts (organization revenue or product-level demand) with 95% confidence bounds, backtesting overlays, model registry metadata, and graceful `INSUFFICIENT_DATA` fallback.
5. **Async Alerts & Scheduled Summaries (`apps.notifications`, Celery + Redis)**
   - Transaction-safe `on_commit` low-stock and order notifications, daily/weekly Celery Beat schedules, email delivery, and an in-app Notification Center.

---

## Repository Structure

```text
├── backend/
│   ├── config/          # Split settings (base, development, production, test), Celery, URLs
│   ├── common/          # BaseModel, OrganizationScopedModel, permissions, exceptions, health
│   ├── apps/            # accounts, organizations, audit, catalog, customers, suppliers, inventory, orders, analytics, forecasting, notifications, reports
│   ├── ml_engine/       # Decoupled preprocessing, EDA, features, splitters, metrics, 5 models, pipeline
│   ├── tests/           # Cross-module security & end-to-end integration tests
│   ├── manage.py
│   └── requirements/    # base.txt, dev.txt, prod.txt
├── frontend/            # React + Vite + Tailwind CSS + Recharts + Lucide React SPA
├── docker/              # Backend (Python 3.13), Frontend (Node 22 -> Nginx 1.27), Nginx proxy config
├── scripts/             # entrypoint.sh & realistic 60-day demo data seeder
├── docs/
│   ├── architecture/    # system-architecture.md, ui-plan.md
│   ├── database/        # er-diagram.md
│   ├── api/             # api-specification.md, openapi-schema.yaml, postman_collection.json
│   └── project-reports/ # deployment-guide.md
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## Quick Start

### Option A: Docker Compose (Recommended for Full Stack + Postgres + Redis + Celery)

1. Copy environment variables:
   ```powershell
   Copy-Item .env.example .env
   ```
   Update `SECRET_KEY` and database passwords in `.env` before production use.
2. Start all services:
   ```powershell
   docker compose up --build -d
   ```
3. Access the platform:
   - **Frontend App:** `http://localhost/`
   - **Swagger / OpenAPI Docs:** `http://localhost/api/v1/docs/`
   - **Health Check:** `http://localhost/api/v1/health/`

### Option B: Local Development (Backend + Frontend)

1. **Backend:**
   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements/dev.txt
   .\.venv\Scripts\python.exe manage.py migrate
   .\.venv\Scripts\python.exe ..\scripts\seed_demo_data.py
   .\.venv\Scripts\python.exe manage.py runserver
   ```
2. **Frontend:**
   ```powershell
   cd frontend
   npm install
   npm run dev
   ```
   Open `http://localhost:5173`.

---

## Automated Verification & API Documentation

Run backend linting, system checks, OpenAPI schema validation, and the full `pytest` suite:
```powershell
cd backend
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe manage.py check --settings=config.settings.test
.\.venv\Scripts\python.exe manage.py spectacular --validate --fail-on-warn --file ..\docs\api\openapi-schema.yaml --settings=config.settings.test
.\.venv\Scripts\python.exe -m pytest
```

Build the frontend production bundle:
```powershell
cd frontend
npm run build
```

Additional documentation:
- [System Architecture](docs/architecture/system-architecture.md)
- [Database ER Diagram](docs/database/er-diagram.md)
- [API Specification](docs/api/api-specification.md) & [Postman Collection](docs/api/postman_collection.json)
- [Deployment Guide](docs/project-reports/deployment-guide.md)
