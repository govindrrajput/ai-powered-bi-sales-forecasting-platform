# API Endpoint Specification (`/api/v1/`)

## Response Envelope
Successful responses:
```json
{
  "success": true,
  "data": {},
  "meta": {
    "timestamp": "2026-12-03T14:00:00Z"
  }
}
```
Paginated responses include `count`, `next`, `previous`, and `results` under `data` (or standard DRF pagination metadata).

Error responses:
```json
{
  "success": false,
  "error": {
    "code": "validation_error",
    "message": "Human-readable summary",
    "details": {}
  }
}
```

## Endpoint Matrix
- **System:** `GET /api/v1/health/`, `GET /api/v1/schema/`, `GET /api/v1/docs/`
- **Auth & Users:** `/api/v1/auth/register/`, `/login/`, `/refresh/`, `/logout/`, `/password-reset/`, `/password-reset/confirm/`, `/me/`, `/users/`, `/users/{id}/roles/`
- **Organizations:** `/api/v1/organizations/`, `/api/v1/organizations/{id}/`
- **Catalog:** `/api/v1/categories/`, `/api/v1/products/`
- **Customers:** `/api/v1/customers/`, `/api/v1/customers/{id}/orders/`, `/api/v1/customers/segments/`
- **Suppliers:** `/api/v1/suppliers/`, `/api/v1/suppliers/{id}/products/`, `/api/v1/purchases/`
- **Orders & Payments:** `/api/v1/orders/`, `/api/v1/orders/{id}/status/`, `/api/v1/orders/{id}/payments/`, `/api/v1/orders/{id}/invoice/`
- **Inventory:** `/api/v1/inventory/`, `/api/v1/inventory/alerts/`, `/api/v1/inventory/adjust/`, `/api/v1/stock-movements/`
- **Analytics & Dashboard:** `/api/v1/dashboard/summary/`, `/api/v1/analytics/sales/`, `/revenue-margins/`, `/categories/`, `/products/`, `/customers/`
- **Forecasting:** `/api/v1/forecasting/runs/`, `/forecasts/`, `/models/`, `/actual-vs-predicted/`
- **Notifications:** `/api/v1/notifications/`, `/notifications/{id}/read/`, `/notifications/read-all/`
- **Reports & Audit:** `/api/v1/reports/export/`, `/api/v1/audit-logs/`
