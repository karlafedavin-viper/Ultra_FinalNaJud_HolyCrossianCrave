# HolyCrossiansCrave — Project Report

**Course:** Data Structures and Algorithms — Final Project
**Project title:** HolyCrossiansCrave — Multi-Vendor Campus Canteen Pre-Ordering and Pickup System
**Application type:** Python (Flask) web application with an SQLite database
**Institution:** Holy Cross of Davao College, Inc. · Davao City

> Fill in the section headers below with your section, instructor, and submission date before printing.

| | |
|---|---|
| Section | _[section]_ |
| Instructor | _[instructor name]_ |
| Date submitted | _[date]_ |
| Repository | _[link or “submitted with source code”]_ |

---

## 1. Problem Statement

Holy Cross of Davao College has several campus food stalls that operate during short break periods. Students currently walk from stall to stall, join long physical lines, and often discover only at the counter that an item is sold out. Vendors, in turn, have no reliable way to see demand in advance, track how much they sold across a day or week, or communicate with the school administration. Administrators also lack a single view of which stalls are operating, who runs them, and how orders are progressing.

The result is wasted break time for students, lost sales and disorganized records for vendors, and weak oversight for the administration. The canteen experience needs a single, role-aware system that lets students order ahead, lets approved vendors manage their own stall and sales, and lets administrators supervise the whole operation.

## 2. Objectives

The project aims to:

1. Build a working Python web application backed by a relational database that supports full Create, Read, Update, and Delete operations.
2. Let students browse stalls, search and sort menus, build a cart, check out with cash on pickup, and track order status.
3. Let vendors apply for a stall, and once approved, manage their stall profile, menu, stock, orders, and sales records.
4. Give administrators oversight of vendor applications, stalls, users, and every order, with role-based restrictions.
5. Apply appropriate data structures and algorithms to organize catalog, cart, order, and sales data, and explain their purpose and efficiency.
6. Validate user input, prevent invalid database operations, and display clear, human-readable messages.
7. Secure user accounts with hashed passwords and role-based access control.
8. Test the system and document its design, results, limitations, and possible improvements.

## 3. Scope

### In scope

- Student self-registration and login; vendor application with administrator approval; administrator accounts.
- Multi-vendor catalog: stalls, products, prices, stock, and photos.
- Catalog search (substring and exact name) and sorting (name, price ascending, price descending).
- Session cart with quantity updates, clear, and a 25-step undo history.
- One-stall-per-checkout rule, live stock validation, and atomic stock deduction.
- Cash-on-pickup orders with a status workflow: `PENDING → PREPARING → READY → COMPLETED`, or `CANCELLED`.
- Receipts, order notifications, and student order history.
- Vendor sales tracking periods and a closed sales history, grouped by product name.
- Administrator applicant approval/rejection, read-only stall directory, user filters, vendor messaging, and order monitoring.
- Photo uploads for stall logos and food items, restricted to safe image types and a 5 MB limit.

### Out of scope

- Real online payment gateways (the system is cash on pickup only).
- Delivery or rider tracking.
- A native mobile app.
- SMS or e-mail delivery of notifications (notifications are in-app).
- Multi-campus or multi-school tenancy.
- Advanced analytics, forecasting, or recommendation engines.

## 4. System Features

### Student

- Browse available stalls with logos and descriptions.
- Search a stall's menu by substring or exact product name.
- Sort the menu by name or by price.
- See per-product photos, prices, and remaining stock.
- Add items to a cart, change quantities, clear the cart, and undo the last cart action.
- Checkout from exactly one stall at a time so food is prepared together.
- Pay cash at pickup and follow the live order status timeline.
- View receipts and notifications; cancel a pending order.

### Vendor

- Register a stall application with a name and a short business description (maximum 200 characters).
- Wait for administrator approval before accessing the vendor workspace.
- Edit stall name, description, availability, and logo.
- Create, edit, deactivate, and delete products; update stock.
- Upload an optional food photo per product.
- Accept and process orders, confirm cash payment, and complete pickups.
- Track sales in an open period and close it with **New Record**, which moves the totals into **Sales History**.
- Read messages from the administrator.

### Administrator

- Dashboard with student/vendor counts, order status counts, active products, pending applicants, and low-stock alerts.
- Approve or reject vendor applications; approving creates or claims a stall and links the vendor.
- Read-only stall directory and stall detail pages with vendor contact details and product lists.
- Message vendors from a stall page.
- Delete stalls only when they have no order history.
- Filter users by role (**All users**, **Student users**, **Vendor users**).
- Monitor or override any order.

## 5. Data Structures

The system uses at least three course data structures meaningfully. Four are listed below.

| Data structure | Where it is used | Why it fits | Expected cost |
|---|---|---|---|
| **Hash table / dictionary** | Session cart `{product_id: quantity}` (`cart_utils.py`); product lookup `{id: row}` during checkout (`services.py`); row maps built from query results (`cart_utils.load_cart_lines`) | The cart is keyed by product ID, so reading, updating, or removing a line is a direct key lookup instead of scanning a list. Lookup maps let checkout resolve product rows in constant average time. | Average **O(1)** per lookup/update; **O(k)** to build a map of `k` lines |
| **List / dynamic array** | Catalog products (`student.stall_detail`), cart lines (`load_cart_lines`), order line snapshots, notification lists, undo history storage | Preserves order for display and iteration. It is the natural output of SQL queries and the input to sorting. | **O(n)** traversal; append **O(1)** amortized |
| **Stack (LIFO)** | Cart undo history in `cart_utils.py`: `push_undo`, `snapshot`, `restore_snapshot`, and `student.cart_undo` using `list.pop()` | Undo is last-in-first-out by definition. Each successful cart change pushes a snapshot; **Undo** pops the most recent one. The stack is capped at 25 snapshots. | Push/pop **O(1)**; memory **O(25)** |
| **Set** | `VALID_TRANSITIONS` status sets and `IMAGE_EXTENSIONS` (`services.py`, `helpers.py`); allowed sort keys (`student.stall_detail`) | Membership tests such as “is this transition allowed?” or “is this file type allowed?” are faster and clearer with a set, and duplicates are impossible. | Membership **O(1)** average |

The undo stack is deliberately bounded: `MAX_UNDO_SNAPSHOTS = 25`, so memory does not grow without limit during a long session.

## 6. Algorithms

The project implements several algorithms. The four major ones are documented with input, process, output, and time complexity.

### 6.1 Menu search (linear search / filtering)

**Where:** `student.stall_detail` in `student.py`.

- **Input:** a stall ID, an optional query string, and an `exact` flag.
- **Process:** fetch the stall's active products, then scan the list once. In exact mode, compare `name.casefold()` to the query; otherwise test whether the query is a substring of the case-folded name.
- **Output:** the filtered list of products plus a human-readable search mode label.
- **Time complexity:** **O(n)** for `n` products in the stall, because every product is inspected once. Case-folding each name adds a factor proportional to name length.
- **Why linear search:** the per-stall catalog is small (tens of items) and already filtered by `stall_id` in SQL, so a linear pass is simpler and faster in practice than building a separate search index.

### 6.2 Menu sorting (comparison sort)

**Where:** `student.stall_detail` in `student.py`.

- **Input:** the filtered product list and one of `name`, `price_asc`, or `price_desc`.
- **Process:** call Python's `sorted()` with a key function. Name sorting uses `name.casefold()`; price sorting uses the tuple `(price, name.casefold())` so ties are broken alphabetically. Descending order uses `reverse=True`.
- **Output:** a new list ordered for display.
- **Time complexity:** **O(n log n)** worst case for `n` products (Python uses Timsort, which is **O(n log n)** worst case and **O(n)** on already-sorted input). Space is **O(n)** for the sorted copy.
- **Why comparison sort:** it is stable, predictable, and adequate for catalog sizes while allowing multiple sort keys with no extra database round trip.

### 6.3 Priority order queue for vendors

**Where:** `vendor.orders` in `vendor.py`.

- **Input:** a vendor's stall ID and an optional status filter.
- **Process:** SQL selects the stall's orders and orders them with `CASE WHEN status = 'PENDING' THEN 0 ELSE 1 END`, then by `created_at ASC, id ASC`. New pending orders therefore rise to the top, and orders inside each group are processed first-in-first-out.
- **Output:** a priority-ordered work queue for the vendor.
- **Time complexity:** the database sorts the filtered rows, effectively **O(n log n)** for `n` matching orders; the `idx_orders_stall_status` and `idx_orders_created` indexes reduce the rows that must be read. The `CASE` expression can prevent a pure index-order scan, whose cost is still dominated by the sort.
- **Why it matters:** it models a real priority queue (pending work first, then FIFO) without adding a separate in-memory heap that would have to be kept in sync with the database.

### 6.4 Order status state machine (decision algorithm)

**Where:** `services.VALID_TRANSITIONS` and `services.change_order_status`.

- **Input:** the order's current status, the requested new status, and the actor's role.
- **Process:** authorize the actor, apply role-specific rules (students may only cancel `PENDING` orders), reject unknown statuses, then test the requested status against the set of allowed transitions for the current status. Completing an order additionally requires `payment_status = 'PAID'`. A valid transition updates the order, adjusts stock on cancellation, and creates notifications inside one transaction.
- **Output:** the new status, or a user-facing `OrderError` explaining why the move is invalid.
- **Time complexity:** **O(1)** for the transition check (set membership) and **O(i)** for stock restoration, where `i` is the number of order items.
- **Why it matters:** the allowed-transition table prevents impossible states such as `COMPLETED → PENDING` and keeps student, vendor, and admin behavior consistent.

### 6.5 Supporting algorithms

- **Atomic checkout** (`services.create_order`): validates `k` cart lines, inserts the order and items, and deducts stock with guarded updates inside one `BEGIN IMMEDIATE` transaction. Time is **O(k)** for cart size, with database index costs; the transaction guarantees all-or-nothing behavior.
- **Sales aggregation** (`services.record_paid_sale`): groups an order's items by product name, then upserts each group into `sales_period_items` and adds to period totals. For `m` distinct product names, the work is **O(m)** upserts, each with an index-assisted lookup; totals are updated in **O(1)**.
- **Catalog lookup during cart rendering** (`cart_utils.load_cart_lines`): one `IN` query for `k` product IDs, a dictionary lookup map, and a linear pass over cart entries, giving **O(k)** work instead of `k` separate queries.

## 7. Database Design

The database is SQLite, created from `schema.sql` by `flask --app app init-db`. It has nine tables:

| Table | Purpose | Key relationships |
|---|---|---|
| `users` | Students, vendors, and administrators | `stall_id → stalls.id` (vendor's stall) |
| `stalls` | Food stalls | referenced by users, products, orders, sales periods |
| `products` | Menu items per stall | `stall_id → stalls.id` |
| `orders` | Order header per student and stall | `student_id → users.id`, `stall_id → stalls.id` |
| `order_items` | Line snapshots with name, quantity, unit price | `order_id → orders.id`, `product_id → products.id` |
| `notifications` | In-app messages | `user_id → users.id`, `order_id → orders.id` |
| `messages` | Admin-to-vendor messages | `vendor_id → users.id`, `admin_id → users.id` |
| `sales_periods` | Open/closed sales records per stall | `stall_id → stalls.id` |
| `sales_period_items` | Per-product totals inside a period | `period_id → sales_periods.id` |

Key design decisions:

- Every table has a primary key; foreign keys use explicit `ON DELETE` behavior (`CASCADE`, `SET NULL`, or `RESTRICT`).
- `order_items` stores a **snapshot** of product name and unit price so receipts stay correct even if a product is later edited or deactivated.
- Stalls with order history cannot be deleted (`RESTRICT`), protecting historical records.
- Each stall has at most one **open** sales period, enforced by a partial unique index.
- Indexes support the common access paths: products by stall, orders by student, orders by stall and status, unread notifications, and unread messages.
- Checkout validates and deducts stock inside one transaction so partial orders cannot occur.

The entity–relationship diagram, use-case diagram, checkout flowchart, sequence diagram, order state diagram, sales-period lifecycle, authentication flow, and validation rules appear in [`docs/architecture.md`](architecture.md).

## 8. Validation and Error Handling

- **Required fields:** names, e-mail, passwords, product fields, and stall names are required and checked on both client and server.
- **Length and range checks:** vendor stall descriptions are limited to 200 characters; prices and stock must be non-negative; quantities must be at least 1.
- **Ownership checks:** vendors can only touch their own stall, products, orders, sales periods, and photo uploads; students can only act on their own cart and orders.
- **Role checks:** `role_required` and `_authorize_order` return HTTP 403 or a friendly error when a role is not allowed.
- **Stock checks:** checkout rejects quantities above stock, re-checks stock with guarded `UPDATE ... WHERE stock >= ?`, and restores stock when an order is cancelled.
- **File checks:** uploads are restricted to PNG, JPG/JPEG, WEBP, and GIF, with a 5 MB request limit; SVG is rejected.
- **Database integrity:** `CHECK` constraints on roles, statuses, booleans, prices, and quantities plus unique e-mails and order numbers.
- **Friendly feedback:** `OrderError` and flash messages explain what went wrong, while 403, 404, and 500 pages replace raw stack traces.

## 9. Authentication and Security

- Passwords are hashed with Werkzeug's `generate_password_hash`; plain-text passwords are never stored.
- Login checks hashes with `check_password_hash` and returns a generic “Incorrect email or password” message.
- Sessions are HTTP-only with `SameSite=Lax`.
- Role-based access separates student, vendor, and admin blueprints.
- Vendor accounts begin as `pending`; unapproved vendors are redirected to a waiting page until an administrator approves them.
- Destructive actions require the correct role and ownership, and are submitted with `POST` forms.

## 10. Testing Results

The automated suite is `tests/test_app.py`, run with:

```bash
.venv/bin/python -m unittest discover -s tests -v
```

**Result: 28 of 28 tests pass.** The full matrix is in [`docs/testing.md`](testing.md) and marks each case as **N** (normal), **B** (boundary), or **I** (invalid/unauthorized). Coverage includes:

- Login and logout for students, vendors, and administrators; invalid passwords.
- Student and vendor registration; duplicate e-mail; vendor description boundaries (blank and 201 characters).
- Vendor application approval and waiting-page gating.
- Role access enforcement (HTTP 403) and vendor isolation (HTTP 404).
- Catalog search and all sort modes.
- Cart add/update/undo; one-stall rule; stock limits.
- Checkout, receipts, cancellation, payment and completion rules.
- Notifications and unread counts.
- Admin applicants, read-only stall pages, user filters, and vendor messaging.
- Stall deletion guards.
- Product management, photo uploads, and upload type rejection.
- Sales period accumulation, **New Record** history, and the absence of a categories table.

Manual browser verification covered desktop, laptop, tablet, and mobile widths, checking layout overflow, image loading, flash messages, and the login/registration flows.

## 11. Limitations

- **Cash only.** There is no online payment integration; payment is confirmed by the vendor at pickup.
- **One stall per checkout.** This keeps food preparation together but prevents combining items from different stalls in one order.
- **SQLite.** Suitable for a single campus deployment but limited for many concurrent writers compared with PostgreSQL or MySQL.
- **In-app notifications only.** There is no e-mail, SMS, or push delivery.
- **Manual sales periods.** Totals stay open until the vendor clicks **New Record**; they do not close automatically at midnight.
- **Simple search.** Search is a linear substring/exact-name scan inside one stall; there is no fuzzy matching, ranking, or global search across stalls.
- **No pagination.** Very large catalogs or order histories would need pagination or virtualization.
- **Limited analytics.** Sales are grouped by product name, not by date range, category, or customer.
- **Development server.** The bundled Flask server is for demonstration and is not production hardened.
- **No password reset or e-mail verification.**
- **Demonstration imagery.** Food photos are sample assets for the demo and should be replaced or properly licensed for public release.

## 12. Future Improvements

- Add pagination and a global multi-stall search with ranking.
- Support online payments and digital receipts with a payment provider.
- Add e-mail/SMS notifications and a password-reset flow.
- Add date-range sales reports, charts, and export to CSV.
- Add per-stall operating hours and automatic order cutoffs.
- Move to PostgreSQL and a production WSGI server for larger deployments.
- Add an audit log for administrator and vendor actions.
- Add automated UI tests and accessibility checks.

## 13. Conclusion

HolyCrossiansCrave meets the project's core goals: it is a Python application with a relational database, complete CRUD operations, meaningful data structures, documented algorithms, a clear multi-role interface, validation, and secure authentication. Students can order ahead and skip the line, vendors can run their stall and track sales, and administrators can supervise applications and orders.

The project demonstrates how a hash-table cart, list-based catalogs, a bounded undo stack, and set-based validation combine with linear search, comparison sorting, priority ordering, and a status state machine to solve a practical campus problem. Testing confirms the main flows and edge cases, while the limitations and future improvements show a realistic path from a course prototype to a production system.

## 14. Contribution Summary

> Replace the sample rows with the actual members and work. Keep one row per member. Percentages should total 100%.

| Member | Role | Contributions | Share |
|---|---|---|---|
| _[Member 1]_ | Project lead / backend | Architecture, database schema, authentication, order workflow, report | _[%]_ |
| _[Member 2]_ | Backend / algorithms | Catalog search and sorting, cart and undo stack, sales aggregation, tests | _[%]_ |
| _[Member 3]_ | Frontend / UI | Templates, responsive stylesheet, login and registration design, browser checks | _[%]_ |
| _[Member 4]_ | Documentation / QA | Test matrix, diagrams, presentation slides, demo script, user manual | _[%]_ |

## 15. References and Acknowledgements

- Python Software Foundation. *Python 3 Documentation* — data structures, sorting, and `collections`.
- Pallets Projects. *Flask Documentation* and *Werkzeug Security Utilities*.
- SQLite Consortium. *SQLite Documentation* — transactions, foreign keys, and partial indexes.
- Holy Cross of Davao College, Inc. — official seal and institution name, used for the project's campus branding.
- Food photography used in the demonstration interface comes from sample/free-use image sources and vendor uploads; replace or verify licensing before public distribution.
- All application code, templates, tests, and documentation in this repository were written for this project.

---

## Appendix A — Requirement Traceability

| PDF requirement | Where it is satisfied |
|---|---|
| Python application | Flask app factory and blueprints (`app.py`, `auth.py`, `student.py`, `vendor.py`, `admin.py`) |
| Working database, CRUD, keys, relationships, sample data | `schema.sql`, `db.py`, `services.py`, `vendor.py`, `admin.py`; 9 tables, 25 seeded products |
| ≥ 3 data structures | Dictionary cart/lookups, lists, stack undo, sets (Section 5) |
| ≥ 2 major algorithms with complexity | Search, sorting, priority queue, state machine (Section 6) |
| Clear interface | Responsive web UI in `templates/` and `static/css/style.css` |
| Validation and error handling | Section 8; `helpers.py`, `services.py`, 403/404/500 pages |
| Authentication and role-based access | Section 9; Werkzeug hashing; `role_required`; vendor approval |
| Source code, database script, sample data | Repository files, `schema.sql`, `flask --app app init-db` |
| Documentation with required sections | This report (Sections 1–15) |
| Flowchart, use-case, ERD, other diagrams | `docs/architecture.md`, `docs/flowcharts/system-flowchart.png`, and the runnable `docs/flowcharts/holycrossianscrave-clean.fprg` |
| Testing evidence for normal, boundary, invalid cases | `docs/testing.md` and 28 automated tests |
| Presentation and live demo | `docs/presentation-outline.md` and the demo script below |
| Contribution summary | Section 14 |

## Appendix B — Live Demo Script (about 8 minutes)

1. **Student:** open `/login` as a student, register or log in, browse stalls, search “siomai”, sort by price, add two items, change a quantity, undo, and check out.
2. **Vendor:** log in as the stall vendor, open **Orders**, move the new order to **PREPARING**, then **READY**; confirm cash payment and complete it.
3. **Sales:** open **Sales tracking** and show the updated money collected, item count, and product breakdown; click **New Record** and show the entry in **Sales History**.
4. **Admin:** log in as the administrator, open **Applicants**, approve a newly registered vendor, show the badge decreasing, open **Stalls** and **Users** filters, and message a vendor.
5. **Security:** demonstrate that a student receives HTTP 403 on an admin URL and that a vendor cannot open another stall's order.
6. **Database:** run `sqlite3 instance/holycrossianscrave.sqlite ".tables"` and a sample `SELECT` to show persisted records.
