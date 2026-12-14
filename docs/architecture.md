# HolyCrossiansCrave — System Design

This document contains the diagrams and design notes required by the project outline.

---

## 1. Entity–relationship diagram

```mermaid
erDiagram
    USERS {
        int id PK
        string name
        string email UK
        string password_hash
        string role
        int stall_id FK
        string approval_status
        string requested_stall_name
        string requested_stall_description
        datetime created_at
    }
    STALLS {
        int id PK
        string name UK
        string description
        string image
        boolean is_available
        datetime created_at
    }
    PRODUCTS {
        int id PK
        int stall_id FK
        string name
        string description
        real price
        int stock
        string image
        boolean is_active
        datetime created_at
    }
    ORDERS {
        int id PK
        string order_number UK
        int student_id FK
        int stall_id FK
        real total
        string payment_method
        string payment_status
        string status
        datetime created_at
        datetime updated_at
    }
    ORDER_ITEMS {
        int id PK
        int order_id FK
        int product_id FK
        string product_name
        int quantity
        real unit_price
        real subtotal
    }
    NOTIFICATIONS {
        int id PK
        int user_id FK
        int order_id FK
        string message
        boolean is_read
        datetime created_at
    }
    MESSAGES {
        int id PK
        int vendor_id FK
        int admin_id FK
        string body
        boolean is_read
        datetime created_at
    }
    SALES_PERIODS {
        int id PK
        int stall_id FK
        datetime started_at
        datetime ended_at
        string status
        real total_collected
        int total_items
    }
    SALES_PERIOD_ITEMS {
        int id PK
        int period_id FK
        string product_name
        int sale_count
        int quantity
        real total
    }

    STALLS ||--o{ USERS : "vendor assignment"
    STALLS ||--o{ PRODUCTS : "sells"
    STALLS ||--o{ ORDERS : "receives"
    STALLS ||--o{ SALES_PERIODS : "tracks"
    USERS ||--o{ ORDERS : "student places"
    ORDERS ||--|{ ORDER_ITEMS : "contains"
    PRODUCTS ||--o{ ORDER_ITEMS : "snapshot reference"
    USERS ||--o{ NOTIFICATIONS : "receives"
    ORDERS ||--o{ NOTIFICATIONS : "triggers"
    USERS ||--o{ MESSAGES : "vendor receives"
    USERS ||--o{ MESSAGES : "admin sends"
    SALES_PERIODS ||--o{ SALES_PERIOD_ITEMS : "aggregates"
```

### Design notes

- `users.stall_id` is populated only after an admin approves a vendor. Pending vendor applications store their requested stall name and description and have no `stall_id`.
- `approval_status` is `pending`, `approved`, or `rejected`. Students and admins are approved immediately.
- Vendor registration requires a short stall description of at most 200 characters. Approval copies `requested_stall_description` onto the stall when the stall is created or claimed.
- Products belong directly to a stall. There is no category table, no `products.category_id`, and no category UI.
- `order_items` keeps `product_name` and `unit_price` snapshots. If a product is edited or deactivated, the historical receipt remains accurate.
- `products.product_id` in `order_items` is nullable with `ON DELETE SET NULL`; the snapshot still preserves the line item.
- `orders.stall_id` is intentionally separate from the product stall, but checkout validates that every cart item belongs to that one stall.
- Vendors own their stall record and products. The admin UI is read-only for stalls and has no product CRUD.
- Admin messages live in `messages`; an admin sends a message to the approved vendor of a stall, and the vendor marks it read by opening the messages page.
- Stalls with order history cannot be deleted. Products referenced by past orders should be deactivated instead of deleted.
- `sales_periods` stores vendor-managed tracking periods. A partial unique index on `(stall_id) WHERE status = 'OPEN'` guarantees at most one open period per stall.
- `sales_period_items` groups paid quantities by product name for one period. It keeps `sale_count` (how many separate paid orders included the product), `quantity` (total units sold), and `total` (sales value).
- Confirming cash payment updates the open period and its item rows in the same transaction as the order payment status.

---

## 2. Use-case diagram

```mermaid
flowchart LR
    Student([Student])
    Vendor([Vendor])
    Admin([Administrator])

    subgraph HolyCrossiansCrave
        Register[Register / log in]
        Browse[Browse stalls and catalog]
        Search[Search and sort products]
        Cart[Manage cart and undo]
        Checkout[Checkout with cash on pickup]
        Receipt[View order status and receipt]
        Cancel[Cancel pending order]
        Notify[Read in-app notifications]

        VendorApply[Apply as vendor with description]
        VendorStall[Manage own stall and logo]
        VendorProducts[Add and edit own products]
        VendorOrders[View own stall orders]
        Status[Update order status]
        Payment[Confirm cash payment]
        Stock[Update product stock]
        Sales[Track sales period]
        NewRecord[Save record to history]
        VendorNotify[Receive order notifications and admin messages]

        Users[Manage users]
        UserFilters[Filter students and vendors]
        Applicants[Approve or reject vendor applicants]
        StallOversight[Review stalls read-only]
        Message[Message vendors]
        Monitor[Monitor orders and payments]
        LowStock[View low-stock list]
    end

    Student --> Register
    Student --> Browse
    Student --> Search
    Student --> Cart
    Student --> Checkout
    Student --> Receipt
    Student --> Cancel
    Student --> Notify

    Vendor --> Register
    Vendor --> VendorApply
    Vendor --> VendorStall
    Vendor --> VendorProducts
    Vendor --> VendorOrders
    Vendor --> Status
    Vendor --> Payment
    Vendor --> Stock
    Vendor --> Sales
    Vendor --> NewRecord
    Vendor --> VendorNotify

    Admin --> Register
    Admin --> Users
    Admin --> UserFilters
    Admin --> Applicants
    Admin --> StallOversight
    Admin --> Message
    Admin --> Monitor
    Admin --> LowStock
    Admin --> Notify
```

---

## 3. Checkout and pickup flowchart

> The whole-system flowchart (login → role routing → student, vendor, and admin paths) is also available as an image: [`flowcharts/system-flowchart.png`](flowcharts/system-flowchart.png). Build it by hand from [`flowcharts/build-sheet.png`](flowcharts/build-sheet.png), or open the ready-made [`flowcharts/holycrossianscrave-clean.fprg`](flowcharts/holycrossianscrave-clean.fprg) in Flowgorithm; the [build guide](flowcharts/flowgorithm-build-guide.md) explains the files. The diagram below zooms in on checkout and pickup.

```mermaid
flowchart TD
    A([Student opens a stall]) --> B[Browse products]
    B --> C[Add items to cart]
    C --> D{Cart products all from one stall?}
    D -- No --> E[Show one-stall warning]
    E --> B
    D -- Yes --> F[Review cart]
    F --> G[Checkout]
    G --> H{Cart valid and stock available?}
    H -- No --> I[Show stock/availability error]
    I --> F
    H -- Yes --> J[Begin SQLite transaction]
    J --> K[Create order with temp number]
    K --> L[Deduct stock atomically]
    L --> M[Insert order item snapshots]
    M --> N[Generate final order number]
    N --> O[Notify student and stall vendors]
    O --> P[Commit transaction]
    P --> Q[Clear cart and show receipt]
    Q --> R[Vendor sees order in the pending queue]
    R --> S[Vendor accepts and prepares]
    S --> T[Vendor marks ready]
    T --> U[Student sees in-app notification]
    U --> V[Student pays cash at pickup]
    V --> W[Vendor confirms payment]
    W --> X[Add sale to the open tracking period]
    X --> Y[Vendor completes order]
    Y --> Z([Receipt history retained])
```

---

## 4. Checkout and payment sequence diagram

```mermaid
sequenceDiagram
    actor Student
    participant Web as Flask / student.py
    participant Service as services.place_order
    participant DB as SQLite
    actor Vendor

    Student->>Web: POST /checkout
    Web->>DB: Read current cart products and stall
    Web->>Service: place_order(student_id, cart)
    Service->>DB: BEGIN IMMEDIATE
    Service->>DB: Validate stall, products, stock
    Service->>DB: INSERT order (temporary number)
    Service->>DB: UPDATE order_number = CE-date-sequence
    loop Each cart line
        Service->>DB: INSERT order_item snapshot
        Service->>DB: UPDATE product SET stock = stock - qty WHERE stock >= qty
    end
    Service->>DB: INSERT notifications (student + stall vendors)
    Service->>DB: COMMIT
    Service-->>Web: order id + order number
    Web-->>Student: Redirect to order detail / receipt
    Vendor->>DB: SELECT pending orders ORDER BY created_at
    Vendor->>DB: UPDATE order status = PREPARING / READY
    Vendor->>DB: UPDATE payment_status = PAID
    Vendor->>DB: Add sale to open sales_period
    Vendor->>DB: UPDATE order status = COMPLETED
    Student->>DB: Read order status and notifications
```

The payment handler calls `record_paid_sale`, which finds the stall's open `sales_periods` row, increments `total_collected` and `total_items`, and upserts one `sales_period_items` row per product name. All of this happens inside the same transaction that marks the order paid.

---

## 5. Order state diagram

```mermaid
stateDiagram-v2
    [*] --> PENDING: Checkout succeeds
    PENDING --> PREPARING: Vendor accepts
    PENDING --> CANCELLED: Student/vendor/admin cancels
    PREPARING --> READY: Food is packed
    PREPARING --> CANCELLED: Vendor/admin cancels
    READY --> COMPLETED: Cash confirmed + vendor/admin completes
    CANCELLED --> [*]
    COMPLETED --> [*]

    note right of PENDING
        UNPAID
        Stock already deducted
    end note
    note right of READY
        UNPAID -> PAID at pickup
    end note
    note left of CANCELLED
        Stock restored in the
        same transaction
    end note
```

Payment state is separate: `UNPAID → PAID`. An order cannot be completed while unpaid. A cancelled order cannot be paid.

---

## 6. Sales tracking period lifecycle

```mermaid
stateDiagram-v2
    [*] --> OPEN: Stall created or New Record clicked
    OPEN --> OPEN: Cash payment recorded
    OPEN --> CLOSED: Vendor clicks New Record
    CLOSED --> [*]

    note right of OPEN
        Stays open across days.
        One open period per stall.
        Dashboard shows its totals.
    end note
    note right of CLOSED
        ended_at set.
        Totals and item rows frozen.
        Visible in Sales History.
    end note
```

- A new stall receives one open period when it is created.
- A paid order updates the open period's `total_collected`, `total_items`, and item aggregates.
- **New Record** closes the open period, inserts a new zeroed period, and leaves the closed record in **Sales History**.
- Calendar date changes do not reset or close a period.

---

## 7. Authentication and authorization flow

```mermaid
flowchart LR
    A[Request] --> B{Session user_id?}
    B -- No --> C[Redirect to /login]
    B -- Yes --> D[Load user from DB]
    D --> E{Account exists?}
    E -- No --> C
    E -- Yes --> F[Set g.user]
    F --> G{Route role allowed?}
    G -- No --> H[403 page]
    G -- Yes --> I[Run view]
    I --> J{Additional ownership check?}
    J -- Yes --> K[Student owns order?]
    J -- Yes --> L[Vendor owns stall?]
    K -- No --> H
    L -- No --> H
    K -- Yes --> M[Allow]
    L -- Yes --> M
    J -- No --> M
```

Role decorators are in `helpers.py`; ownership checks are repeated in queries and services so a vendor cannot view another stall’s order or sales period, and a student cannot view another student’s order.

---

## 8. Validation rules

| Area | Rule |
|---|---|
| Account | Valid email, unique email, password ≥ 8 characters, role in student/vendor/admin |
| Vendor application | Stall name required; description required, maximum 200 characters; account starts pending with no stall |
| Vendor approval | Admin only; creates a new stall or claims an unassigned stall with that name; applies the requested description |
| Vendor access | Pending/rejected vendors are redirected to the waiting page |
| Stall | Name required; description optional but capped at 200 characters when edited; unavailable stalls cannot receive new orders; optional logo image; vendor-managed |
| Product | Non-negative price and stock; optional photo; duplicates per stall rejected |
| Images | PNG, JPG/JPEG, WEBP, or GIF only; maximum 5 MB per upload |
| Messages | Admin-only sender; approved vendor recipient; non-empty body |
| Cart | Positive quantity; quantity ≤ stock; one stall; active product and stall |
| Checkout | Revalidate every line; atomic stock deduction; rollback on any failure |
| Order | Valid status transition only; completion requires paid status |
| Payment | Vendor/admin only; READY or COMPLETED; cancelled order cannot be paid |
| Sales period | At most one open period per stall; only the stall’s vendor can close it; closed periods are immutable |
| Deletion | Stalls with order history are protected; products with order history are deactivated |

---

## 9. Database transaction strategy

Checkout uses `BEGIN IMMEDIATE` so the write lock is acquired before stock is validated and deducted. This prevents two simultaneous checkouts from both succeeding against the same last unit. Each stock update includes `WHERE stock >= ?`; a zero-row update aborts and rolls back the entire order. Status cancellation restores stock in the same transaction that changes the status. Notifications are inserted inside the same transaction as the order or status change.

Confirming cash payment also runs in one transaction: the order is marked `PAID`, the stall’s open sales period is updated, and the period’s product aggregates are upserted. If any step fails, the payment is not recorded and the sales period is unchanged. Starting a new record closes the old period and inserts the new one in a single transaction, so a stall can never end up with two open periods.
