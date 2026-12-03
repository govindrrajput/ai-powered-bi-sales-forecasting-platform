# Database ER Diagram & Schema Standards

## Entity Relationship Diagram

```mermaid
erDiagram
    ORGANIZATIONS ||--o{ USERS : "employs"
    ORGANIZATIONS ||--o{ USER_ROLES : "scopes"
    ORGANIZATIONS ||--o{ CATEGORIES : "owns"
    ORGANIZATIONS ||--o{ PRODUCTS : "owns"
    ORGANIZATIONS ||--o{ CUSTOMERS : "owns"
    ORGANIZATIONS ||--o{ SUPPLIERS : "owns"
    ORGANIZATIONS ||--o{ ORDERS : "owns"
    ORGANIZATIONS ||--o{ INVENTORY : "owns"
    ORGANIZATIONS ||--o{ STOCK_MOVEMENTS : "owns"
    ORGANIZATIONS ||--o{ ML_MODELS : "owns"
    ORGANIZATIONS ||--o{ FORECAST_RUNS : "owns"
    ORGANIZATIONS ||--o{ FORECASTS : "owns"
    ORGANIZATIONS ||--o{ NOTIFICATIONS : "owns"
    ORGANIZATIONS ||--o{ AUDIT_LOGS : "records"

    USERS ||--o{ USER_ROLES : "assigned"
    ROLES ||--o{ USER_ROLES : "grants"
    USERS ||--o{ ORDERS : "creates"
    USERS ||--o{ STOCK_MOVEMENTS : "performs"
    USERS ||--o{ FORECAST_RUNS : "triggers"
    USERS ||--o{ NOTIFICATIONS : "receives"
    USERS ||--o{ AUDIT_LOGS : "acts"

    CATEGORIES ||--o{ CATEGORIES : "parent_of"
    CATEGORIES ||--o{ PRODUCTS : "classifies"

    PRODUCTS ||--o{ SUPPLIER_PRODUCTS : "sourced_via"
    SUPPLIERS ||--o{ SUPPLIER_PRODUCTS : "supplies"
    SUPPLIERS ||--o{ PURCHASE_RECORDS : "bills"
    PRODUCTS ||--o{ PURCHASE_RECORDS : "restocked_in"

    PRODUCTS ||--|| INVENTORY : "tracked_by"
    PRODUCTS ||--o{ STOCK_MOVEMENTS : "logs"
    PRODUCTS ||--o{ ORDER_ITEMS : "sold_in"
    PRODUCTS ||--o{ FORECASTS : "forecasted_for"

    CUSTOMERS ||--o{ ORDERS : "places"
    ORDERS ||--o{ ORDER_ITEMS : "contains"
    ORDERS ||--o{ PAYMENTS : "settled_by"

    ML_MODELS ||--o{ FORECAST_RUNS : "evaluated_in"
    FORECAST_RUNS ||--o{ FORECASTS : "produces"
```

## Database Design Standards
- **Primary Keys:** UUIDv4 across all business entities (`UUIDField`).
- **Monetary Precision:** `DecimalField(max_digits=14, decimal_places=2)` for prices, costs, totals, taxes, and discounts.
- **Referential Integrity:** `PROTECT` on financial/historical links (`Order -> Customer`, `OrderItem -> Product`, `Product -> Category`).
- **Auditability:** `OrderItem` snapshots `unit_price` and `unit_cost` at order creation so margin analytics remain invariant if product catalog prices change later.
- **Inventory Ledger:** `Inventory.quantity_on_hand >= 0` enforced via DB `CheckConstraint`; every change writes an immutable `StockMovement` row inside the same DB transaction.
