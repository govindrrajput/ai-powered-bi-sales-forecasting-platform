# Frontend UI & UX Architecture Plan

## Design System
- **Palette:** Clean neutral slate surfaces (`#F8FAFC` background, `#FFFFFF` cards, `#E2E8F0` borders), deep slate typography (`#0F172A`), crisp indigo/blue primary accent (`#2563EB`), semantic status tokens (emerald success, amber warning, rose danger).
- **Layout Shell:** Fixed responsive left sidebar navigation + sticky top bar (global org badge, date range selector, notification bell, user profile menu) + structured main content grid.
- **Core UI Components:** `DataTable` (sortable, searchable, paginated), `KpiCard` (delta badge + period label), `Modal`, `ConfirmDialog`, `ToastContainer`, `LoadingSkeleton`, `EmptyState`, `ErrorBanner`.

## Planned Views
1. **Authentication:** Login, Register Organization & Admin, Forgot/Reset Password.
2. **Executive Dashboard:** Revenue, Orders, Customers, Products, AOV, Monthly Sales, Growth %, Recent Transactions, Top Products, Low-Stock Alerts, Revenue Trend & Forecast Preview.
3. **Catalog & Inventory:** Products/Categories CRUD, SKU/Pricing, Inventory valuation, Stock-In/Out/Adjustment modal, Stock Movement ledger.
4. **CRM & Procurement:** Customers directory, purchase history, repeat/VIP segments; Suppliers, product links & purchase records.
5. **Orders & Invoicing:** Multi-item order builder with real-time tax/discount calculation, payment recording, PDF invoice download.
6. **BI & Forecasting:** Interactive Recharts views (daily/weekly/monthly/yearly sales, profit margins, category/product breakdown, date-range comparison) + 30/60/90-day Forecasting view with confidence interval bands and model evaluation metrics table (MAE, RMSE, MAPE).
7. **Reports, Notifications & Settings:** Export center (CSV/XLSX/PDF), Notification inbox, Organization & Role management.
