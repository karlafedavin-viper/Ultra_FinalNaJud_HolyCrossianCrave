-- HolyCrossiansCrave database schema
-- SQLite / Python sqlite3
--
-- Design notes:
--   * Order items keep a snapshot of the product name and unit price so receipts
--     remain correct even if a product is edited or deactivated later.
--   * Products referenced by past orders should normally be deactivated rather
--     than deleted. The application also keeps snapshots in order_items.
--   * Sales are grouped into vendor-managed tracking periods. A period stays open
--     across days and only closes when the vendor starts a new record.

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS sales_period_items;
DROP TABLE IF EXISTS sales_periods;
DROP TABLE IF EXISTS messages;
DROP TABLE IF EXISTS notifications;
DROP TABLE IF EXISTS order_items;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS users;
DROP TABLE IF EXISTS stalls;

CREATE TABLE stalls (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT    NOT NULL UNIQUE,
    description   TEXT    NOT NULL DEFAULT '',
    image         TEXT,
    is_available  INTEGER NOT NULL DEFAULT 1 CHECK (is_available IN (0, 1)),
    created_at    TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE users (
    id                        INTEGER PRIMARY KEY AUTOINCREMENT,
    name                      TEXT    NOT NULL,
    email                     TEXT    NOT NULL COLLATE NOCASE UNIQUE,
    password_hash             TEXT    NOT NULL,
    role                      TEXT    NOT NULL CHECK (role IN ('student', 'vendor', 'admin')),
    stall_id                  INTEGER REFERENCES stalls(id) ON DELETE SET NULL,
    approval_status           TEXT    NOT NULL DEFAULT 'approved'
                                      CHECK (approval_status IN ('pending', 'approved', 'rejected')),
    requested_stall_name      TEXT,
    requested_stall_description TEXT,
    created_at                TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE products (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    stall_id      INTEGER NOT NULL REFERENCES stalls(id) ON DELETE CASCADE,
    name          TEXT    NOT NULL,
    description   TEXT    NOT NULL DEFAULT '',
    price         REAL    NOT NULL CHECK (price >= 0),
    stock         INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0),
    image         TEXT,
    is_active     INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at    TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE orders (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    order_number   TEXT    NOT NULL UNIQUE,
    student_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    stall_id       INTEGER NOT NULL REFERENCES stalls(id) ON DELETE RESTRICT,
    total          REAL    NOT NULL CHECK (total >= 0),
    payment_method TEXT    NOT NULL DEFAULT 'CASH ON PICKUP'
                           CHECK (payment_method = 'CASH ON PICKUP'),
    payment_status TEXT    NOT NULL DEFAULT 'UNPAID'
                           CHECK (payment_status IN ('UNPAID', 'PAID')),
    status         TEXT    NOT NULL DEFAULT 'PENDING'
                           CHECK (status IN ('PENDING', 'PREPARING', 'READY', 'COMPLETED', 'CANCELLED')),
    created_at     TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at     TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE order_items (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id     INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    product_id   INTEGER REFERENCES products(id) ON DELETE SET NULL,
    product_name TEXT    NOT NULL,
    quantity     INTEGER NOT NULL CHECK (quantity > 0),
    unit_price   REAL    NOT NULL CHECK (unit_price >= 0),
    subtotal     REAL    NOT NULL CHECK (subtotal >= 0)
);

CREATE TABLE notifications (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    order_id   INTEGER REFERENCES orders(id) ON DELETE CASCADE,
    message    TEXT    NOT NULL,
    is_read    INTEGER NOT NULL DEFAULT 0 CHECK (is_read IN (0, 1)),
    created_at TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE messages (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    vendor_id  INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    admin_id   INTEGER REFERENCES users(id) ON DELETE SET NULL,
    body       TEXT    NOT NULL,
    is_read    INTEGER NOT NULL DEFAULT 0 CHECK (is_read IN (0, 1)),
    created_at TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- A tracking period accumulates paid sales until the vendor starts a new one.
CREATE TABLE sales_periods (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    stall_id        INTEGER NOT NULL REFERENCES stalls(id) ON DELETE CASCADE,
    started_at      TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ended_at        TEXT,
    status          TEXT    NOT NULL DEFAULT 'OPEN'
                            CHECK (status IN ('OPEN', 'CLOSED')),
    total_collected REAL    NOT NULL DEFAULT 0 CHECK (total_collected >= 0),
    total_items     INTEGER NOT NULL DEFAULT 0 CHECK (total_items >= 0)
);

CREATE TABLE sales_period_items (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    period_id    INTEGER NOT NULL REFERENCES sales_periods(id) ON DELETE CASCADE,
    product_name TEXT    NOT NULL,
    sale_count   INTEGER NOT NULL DEFAULT 0 CHECK (sale_count >= 0),
    quantity     INTEGER NOT NULL CHECK (quantity > 0),
    total        REAL    NOT NULL CHECK (total >= 0),
    UNIQUE (period_id, product_name)
);

CREATE INDEX idx_users_stall ON users(stall_id);
CREATE INDEX idx_messages_vendor_unread ON messages(vendor_id, is_read);
CREATE INDEX idx_sales_periods_stall ON sales_periods(stall_id, status);
CREATE INDEX idx_sales_items_period ON sales_period_items(period_id);
CREATE UNIQUE INDEX idx_sales_period_one_open
    ON sales_periods(stall_id) WHERE status = 'OPEN';
CREATE INDEX idx_products_stall ON products(stall_id);
CREATE INDEX idx_orders_student ON orders(student_id);
CREATE INDEX idx_orders_stall_status ON orders(stall_id, status);
CREATE INDEX idx_orders_created ON orders(created_at);
CREATE INDEX idx_order_items_order ON order_items(order_id);
CREATE INDEX idx_notifications_user_unread ON notifications(user_id, is_read);
