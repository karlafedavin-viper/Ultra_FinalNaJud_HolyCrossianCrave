# HolyCrossiansCrave

Multi-vendor campus canteen pre-ordering and pickup system for Holy Cross of Davao College.

Students browse a stall, build a cart, check out with cash on pickup, and track the order. Vendors apply for a stall, and once an administrator approves them they manage their own stall, logo, menu, stock, photos, pickup orders, and sales tracking periods. Admins approve applicants, review stalls read-only, message vendors, manage users, and monitor every order.

Built with Flask + SQLite. No JavaScript framework, no CDN, no external services.

---

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m flask --app app run --debug --port 5055
```

Open **http://127.0.0.1:5055**. (On macOS, port 5000 is often occupied by AirPlay Receiver, so the project uses 5055.)

On first run the app creates `instance/holycrossianscrave.sqlite`, loads five stalls with 25 products, creates one administrator account, and creates a pre-approved vendor account for each stall. Every stall also starts with one open sales tracking period. Students register themselves; new vendor applications wait for admin approval.

Reset the demo database at any time:

```bash
python -m flask --app app init-db
```

---

## Demo accounts

| Role | Name | Email | Password | Stall |
|---|---|---|---|---|
| Admin | HolyCrossiansCrave Admin | `admin@holycrossianscrave.test` | `Admin123!` | — |
| Vendor | Mara Lim | `siomai@holycrossianscrave.test` | `Siomai123!` | Siomai Stall |
| Vendor | Liza Reyes | `freshsips@holycrossianscrave.test` | `FreshSips123!` | Fresh Sips |
| Vendor | Ben Tan | `waffle@holycrossianscrave.test` | `Waffle123!` | Waffle |
| Vendor | Paolo Cruz | `potato@holycrossianscrave.test` | `Potato123!` | Potato Corner |
| Vendor | Ana Gomez | `chicken@holycrossianscrave.test` | `Chicken123!` | Chicken |

Register a student at `/register`. To try the approval flow, register a new vendor account: the application stays pending until an admin approves it from **Admin → Applicants**. Approving a vendor with an existing stall name claims that stall; a new name creates a new stall.

---

## Features

**Student**
- Browse stalls, search the catalog, and sort by name or price.
- See each stall's logo and each food's photo.
- Cart with quantity updates, clear, and undo.
- One-stall checkout, live stock checks, and cash on pickup.
- Order status timeline, receipt, cancellation, and notifications.

**Vendor**
- Register a stall application with a short business description (up to 200 characters) and wait for admin approval.
- After approval: edit stall name, description, availability, and logo.
- Add, edit, delete, activate, and deactivate products.
- Upload an optional food photo for each product.
- Update stock, process orders, confirm cash, and complete pickups.
- **Sales Tracking Periods** showing products sold, number of items sold, total quantity sold, and money collected.
- Sales accumulate across days until the vendor clicks **New Record**, which saves the current record to **Sales History** and starts a zeroed period. Closed records stop updating.
- Read admin messages.

**Admin**
- Dashboard with role counts, order status, active products, pending applicants, and low-stock alerts.
- **Applicants** section with **Approve** and **Reject** actions and a pending-count badge in the navigation bar.
- Separate **Stalls** section with a read-only stall directory.
- Read-only stall pages with vendor name and email, product list, and message form.
- Message vendors directly from a stall page.
- Delete stalls when they have no order history.
- **Users** section with **All users**, **Student users**, and **Vendor users** filters.
- Monitor or override every order.
- No stall editing, no Categories section, no Products section, no Add user form, and no cash-collected card.

---

## Sales tracking periods

Each stall has exactly one open `sales_periods` record at a time. When a vendor confirms a cash payment, the paid order is added to that open record:

- `total_collected` increases by the order total.
- `total_items` increases by the total quantity purchased.
- `sales_period_items` groups the order by product name and tracks how many separate sales included it (`sale_count`), the total quantity sold, and the sales total.

The period does **not** reset at midnight or at the end of a day. It stays open until the vendor clicks **New Record**:

1. The open period is marked `CLOSED` with an `ended_at` timestamp.
2. A fresh zeroed period is inserted for the same stall.
3. The closed period and its item breakdown appear under **Sales History**.
4. Later payments go only to the new open period.

The vendor dashboard's **Money collected** card always reflects the current open period.

---

## Changing stall logos and food photos

Uploads are done **inside the website**; you do not need to edit files by hand.

### Change a stall logo

1. Log in as the vendor account for that stall.
2. Click **My stall** in the navigation bar.
3. Under **Stall logo**, click **Choose file** and pick a PNG, JPG/JPEG, WEBP, or GIF image.
4. Click **Save stall**.
5. The new logo immediately replaces the old one on the student homepage, the stall page, and the vendor dashboard.

To remove a logo, tick **Remove current logo**, then click **Save stall**. The stall falls back to its food emoji.

### Change a food photo

1. Log in as the vendor account for that stall.
2. Click **Products** in the navigation bar.
3. Find the food item and click **Edit**.
4. Under **Food photo**, click **Choose file** and pick an image.
5. Click **Save changes**.

You can also expand **Manage food photos** at the bottom of the Products page for a quick photo-only upload. Tick **Remove current photo** and save to return to the first-letter placeholder.

Accepted formats are PNG, JPG/JPEG, WEBP, and GIF up to 5 MB. Uploaded files are stored under `static/uploads/stalls/` and `static/uploads/products/`.

---

## Demo flow

1. Log in as `siomai@holycrossianscrave.test` / `Siomai123!` and open **Sales tracking**. The current period starts at ₱0.00.
2. Register a student account at `/register`.
3. Open **Siomai Stall**, add a product, and check out with cash on pickup.
4. Log in as the Siomai vendor and open **Orders**.
5. Accept and prepare the order, then mark it ready.
6. Confirm cash payment and complete the order.
7. Open **Sales tracking**: **Money collected**, **Total items sold**, and the product breakdown now include the order.
8. Click **New Record**. The current period resets to zero and the old totals appear under **Sales History**.
9. Log in as the admin to review **Applicants**, the pending badge, **Stalls**, **Users** filters, the read-only stall page, and the message form.

To demonstrate a vendor application:

1. Log out and register a vendor with a stall name and a short description.
2. Log in as the admin; the **Applicants** link shows a count badge.
3. Approve the application. The vendor is linked to the stall, and the description appears on the stall.
4. Log in as the new vendor and manage the stall, products, orders, and sales.

---

## Project structure

```text
.
├── app.py               # App factory, filters, error pages
├── auth.py              # Register, login, logout, vendor applications
├── student.py           # Catalog, cart, checkout, orders, notifications
├── vendor.py            # Stall profile, products, orders, messages, sales periods
├── admin.py             # Applicants, stall oversight, users, order monitoring
├── services.py          # Checkout, status transitions, sales aggregation, notifications
├── cart_utils.py        # Session cart and undo history
├── helpers.py           # Decorators, filters, shared queries
├── db.py                # SQLite connection, schema init, demo seed
├── schema.sql           # Nine tables, constraints, indexes
├── templates/           # Jinja templates grouped by role
├── static/css/style.css # Responsive theme
├── static/img/          # HCDC seal and HolyCrossiansCrave logos
├── static/uploads/      # Uploaded stall logos and food photos
├── tests/test_app.py    # 28 integration tests
└── docs/                # Report, diagrams, testing evidence, slide outline
```

---

## Database

Nine tables: `users`, `stalls`, `products`, `orders`, `order_items`, `notifications`, `messages`, `sales_periods`, `sales_period_items`.

Important rules:
- Emails are unique and case-insensitive.
- Vendor accounts start with `approval_status = 'pending'` and no stall.
- Vendor registration requires a stall name and a description of at most 200 characters.
- An admin approval creates or claims a stall, links the vendor, and applies the requested description.
- Pending or rejected vendors are redirected to a waiting page.
- Vendors can only manage their own stall, products, stock, orders, and sales periods.
- Products belong directly to a stall; there is no category table.
- Checkout validates and deducts stock in one transaction.
- Order items keep name and price snapshots so old receipts stay accurate.
- Stalls with order history cannot be deleted.
- Each stall has at most one open sales period, enforced by a partial unique index.
- Confirming cash payment records the sale into the open period in the same transaction.

See [`docs/architecture.md`](docs/architecture.md) for the ERD and diagrams.

---

## Documentation

- [`docs/project-report.md`](docs/project-report.md) — problem statement, objectives, scope, features, data structures, algorithms with time complexity, database design, limitations, testing results, conclusion, and contribution summary.
- [`docs/architecture.md`](docs/architecture.md) — ERD, use-case diagram, checkout flowchart, sequence diagram, order state diagram, sales-period lifecycle, and authentication flow.
- [`docs/testing.md`](docs/testing.md) — test matrix with normal, boundary, and invalid cases.
- [`docs/presentation-outline.md`](docs/presentation-outline.md) — rubric-aligned slide plan, demo script, and speaking assignments.
- [`docs/flowcharts/system-flowchart.png`](docs/flowcharts/system-flowchart.png) — system flowchart (login → role routing → student, vendor, admin) with a [build guide](docs/flowcharts/flowgorithm-build-guide.md), a runnable [`holycrossianscrave-clean.fprg`](docs/flowcharts/holycrossianscrave-clean.fprg), and a numbered [`build-sheet.png`](docs/flowcharts/build-sheet.png) plus [step-by-step manual](docs/flowcharts/flowgorithm-step-by-step.md) for rebuilding it by hand.

---

## Testing

```bash
.venv/bin/python -m unittest discover -s tests -v
```

The 28-test suite covers login and registration, vendor description validation, vendor application/approval, waiting-page gating, role access, vendor isolation, catalog search and sorting, cart add/update/undo, one-stall and stock limits, checkout, receipts, cancellation, payment/completion rules, notifications, admin applicants and read-only stall pages, admin user filters, admin messaging, stall deletion guards, vendor product management, photo uploads, sales period accumulation, **New Record** history, and the absence of the categories table.

See [`docs/testing.md`](docs/testing.md) for the test matrix.

---

## Deploy to Render

The repo includes `render.yaml`, a `Procfile`, and `.python-version` (3.13.5).

1. Push the repository to GitHub.
2. In Render, choose **New + → Blueprint**, select the repo, and click **Apply**.
3. Render creates the `holycrossianscrave` web service from `render.yaml` and generates a `SECRET_KEY`. Wait for the health check on `/login` to pass.

Equivalent manual web service settings:

| Setting | Value |
|---|---|
| Runtime | Python |
| Build command | `pip install -r requirements.txt` |
| Start command | `gunicorn app:app --bind 0.0.0.0:$PORT --workers 1 --threads 4 --timeout 120` |
| Health check path | `/login` |
| `SECRET_KEY` | generate a long random value |
| `FLASK_ENV` | `production` |
| `SESSION_COOKIE_SECURE` | `true` |

Notes for the free plan:

- The service sleeps after inactivity, so the first visit can take up to a minute.
- The filesystem is ephemeral. The SQLite database and newly uploaded photos reset on each deploy or restart, then the demo data is re-seeded automatically.
- Seeded demo accounts (see [Demo accounts](#demo-accounts)) are public. Change or remove them before using real data.
- For persistent data, use a paid instance with a disk mounted at `/var/data` and set `HOLYCROSSIANSCRAVE_DATABASE=/var/data/holycrossianscrave.sqlite` and `HOLYCROSSIANSCRAVE_UPLOADS=/var/data/uploads`.

---

## Security notes

- Passwords are hashed with Werkzeug.
- Flask sessions are HTTP-only, `SameSite=Lax`, and `Secure` in production.
- Set a real `SECRET_KEY` outside development; the app refuses to start in production with the development key.
- The built-in Flask server is for development only.
