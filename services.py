"""Business logic for checkout and order workflow.

Keeping these operations outside the route modules makes stock validation,
status transitions, and notification creation consistent across student,
vendor, and administrator screens.
"""

from __future__ import annotations

from datetime import datetime
import uuid

from db import get_db

VALID_TRANSITIONS = {
    "PENDING": {"PREPARING", "CANCELLED"},
    "PREPARING": {"READY", "CANCELLED"},
    "READY": {"COMPLETED"},
    "COMPLETED": set(),
    "CANCELLED": set(),
}


class OrderError(Exception):
    """A user-facing checkout or order workflow error."""


def create_notification(user_id, order_id, message):
    get_db().execute(
        """INSERT INTO notifications (user_id, order_id, message)
           VALUES (?, ?, ?)""",
        (user_id, order_id, message),
    )


def notify_stall_vendors(stall_id, order_id, message):
    vendors = get_db().execute(
        "SELECT id FROM users WHERE role = 'vendor' AND stall_id = ?",
        (stall_id,),
    ).fetchall()
    for vendor in vendors:
        create_notification(vendor["id"], order_id, message)


def place_order(student_id, cart):
    """Validate the cart, create an order, deduct stock, and notify both sides.

    Raises :class:`OrderError` with a friendly message when anything is stale
    or invalid. All writes happen in one SQLite transaction.
    """
    items = cart.get("items", {})
    stall_id = cart.get("stall_id")

    if not items:
        raise OrderError("Your cart is empty.")
    if not stall_id:
        raise OrderError("Your cart is missing a stall.")

    try:
        requested = {int(product_id): int(quantity) for product_id, quantity in items.items()}
    except (TypeError, ValueError):
        raise OrderError("Your cart contains an invalid quantity.") from None

    if any(quantity <= 0 for quantity in requested.values()):
        raise OrderError("Quantities must be at least 1.")

    db = get_db()
    try:
        db.execute("BEGIN IMMEDIATE")

        stall = db.execute(
            "SELECT id, name, is_available FROM stalls WHERE id = ?",
            (stall_id,),
        ).fetchone()
        if stall is None:
            raise OrderError("The selected stall no longer exists.")
        if not stall["is_available"]:
            raise OrderError("This stall is currently unavailable.")

        placeholders = ",".join("?" for _ in requested)
        rows = db.execute(
            f"""SELECT p.* FROM products p WHERE p.id IN ({placeholders})""",
            list(requested.keys()),
        ).fetchall()
        products = {row["id"]: row for row in rows}

        if len(products) != len(requested):
            raise OrderError("One or more products in your cart no longer exist. Please refresh your cart.")

        total = 0.0
        order_lines = []

        for product_id, quantity in requested.items():
            product = products[product_id]
            if product["stall_id"] != stall_id:
                raise OrderError("A single checkout may only contain products from one stall.")
            if not product["is_active"]:
                raise OrderError(f"{product['name']} is no longer available.")
            if quantity > product["stock"]:
                raise OrderError(
                    f"Only {product['stock']} unit(s) of {product['name']} remain in stock."
                )

            unit_price = round(float(product["price"]), 2)
            subtotal = round(unit_price * quantity, 2)
            total = round(total + subtotal, 2)
            order_lines.append((product, quantity, unit_price, subtotal))

        temp_number = f"TMP-{uuid.uuid4().hex}"
        cursor = db.execute(
            """INSERT INTO orders
                   (order_number, student_id, stall_id, total, payment_method,
                    payment_status, status)
               VALUES (?, ?, ?, ?, 'CASH ON PICKUP', 'UNPAID', 'PENDING')""",
            (temp_number, student_id, stall_id, total),
        )
        order_id = cursor.lastrowid
        order_number = f"CE-{datetime.now():%Y%m%d}-{order_id:04d}"
        db.execute(
            "UPDATE orders SET order_number = ? WHERE id = ?",
            (order_number, order_id),
        )

        for product, quantity, unit_price, subtotal in order_lines:
            db.execute(
                """INSERT INTO order_items
                       (order_id, product_id, product_name, quantity, unit_price, subtotal)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    order_id,
                    product["id"],
                    product["name"],
                    quantity,
                    unit_price,
                    subtotal,
                ),
            )
            updated = db.execute(
                """UPDATE products
                   SET stock = stock - ?
                   WHERE id = ? AND stock >= ? AND is_active = 1""",
                (quantity, product["id"], quantity),
            )
            if updated.rowcount != 1:
                raise OrderError(
                    f"{product['name']} just went out of stock. Please update your cart."
                )

        student = db.execute(
            "SELECT name FROM users WHERE id = ?", (student_id,)
        ).fetchone()
        db.execute(
            """INSERT INTO notifications (user_id, order_id, message)
               VALUES (?, ?, ?)""",
            (
                student_id,
                order_id,
                f"Order {order_number} was placed with {stall['name']}. "
                f"Total: ₱{total:,.2f}. Pay in cash at pickup.",
            ),
        )
        notify_stall_vendors(
            stall_id,
            order_id,
            f"New order {order_number} from {student['name']}: "
            f"{sum(requested.values())} item(s), total ₱{total:,.2f}.",
        )

        db.commit()
    except Exception:
        db.rollback()
        raise

    return {"id": order_id, "order_number": order_number, "total": total}


def _authorize_order(order, actor_role, stall_id=None, student_id=None):
    if actor_role == "vendor":
        if stall_id is None or order["stall_id"] != stall_id:
            raise OrderError("You can only manage orders for your own stall.")
    elif actor_role == "student":
        if student_id is None or order["student_id"] != student_id:
            raise OrderError("You can only manage your own orders.")
    elif actor_role != "admin":
        raise OrderError("You are not allowed to manage this order.")


def change_order_status(order_id, new_status, actor_role, stall_id=None, student_id=None):
    """Apply a valid status transition and create the relevant notifications."""
    if new_status not in {"PREPARING", "READY", "COMPLETED", "CANCELLED"}:
        raise OrderError("Unknown order status.")

    db = get_db()
    order = db.execute(
        """SELECT o.*, s.name AS stall_name, u.name AS student_name
           FROM orders o
           JOIN stalls s ON s.id = o.stall_id
           JOIN users u ON u.id = o.student_id
           WHERE o.id = ?""",
        (order_id,),
    ).fetchone()
    if order is None:
        raise OrderError("Order not found.")

    _authorize_order(order, actor_role, stall_id=stall_id, student_id=student_id)

    if actor_role == "student" and new_status != "CANCELLED":
        raise OrderError("Students may only cancel a pending order.")
    if actor_role == "student" and order["status"] != "PENDING":
        raise OrderError("Only pending orders can be cancelled.")

    if new_status not in VALID_TRANSITIONS.get(order["status"], set()):
        raise OrderError(
            f"Order cannot move from {order['status'].title()} to {new_status.title()}."
        )
    if new_status == "COMPLETED" and order["payment_status"] != "PAID":
        raise OrderError("Confirm cash payment before completing the order.")

    try:
        db.execute("BEGIN IMMEDIATE")

        if new_status == "CANCELLED":
            item_rows = db.execute(
                "SELECT product_id, quantity FROM order_items WHERE order_id = ?",
                (order_id,),
            ).fetchall()
            for item in item_rows:
                if item["product_id"] is not None:
                    db.execute(
                        "UPDATE products SET stock = stock + ? WHERE id = ?",
                        (item["quantity"], item["product_id"]),
                    )

        db.execute(
            "UPDATE orders SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (new_status, order_id),
        )

        if actor_role == "student":
            notify_stall_vendors(
                order["stall_id"],
                order_id,
                f"Order {order['order_number']} was cancelled by {order['student_name']}.",
            )
        elif new_status == "CANCELLED":
            create_notification(
                order["student_id"],
                order_id,
                f"Order {order['order_number']} was cancelled by the stall. "
                "Any deducted stock has been restored.",
            )
            notify_stall_vendors(
                order["stall_id"],
                order_id,
                f"Order {order['order_number']} was cancelled.",
            )
        elif new_status == "PREPARING":
            create_notification(
                order["student_id"],
                order_id,
                f"Your order {order['order_number']} is now being prepared.",
            )
        elif new_status == "READY":
            create_notification(
                order["student_id"],
                order_id,
                f"Your order {order['order_number']} is ready for pickup. "
                f"Please prepare ₱{float(order['total']):,.2f} in cash.",
            )
        elif new_status == "COMPLETED":
            create_notification(
                order["student_id"],
                order_id,
                f"Order {order['order_number']} is complete. Thank you for ordering from "
                f"{order['stall_name']}!",
            )

        db.commit()
    except Exception:
        db.rollback()
        raise

    return new_status


def mark_order_paid(order_id, actor_role, stall_id=None):
    """Record cash payment at pickup and add the sale to the open tracking period."""
    if actor_role not in {"vendor", "admin"}:
        raise OrderError("Only the stall vendor can confirm cash payment.")

    db = get_db()
    order = db.execute(
        "SELECT * FROM orders WHERE id = ?", (order_id,)
    ).fetchone()
    if order is None:
        raise OrderError("Order not found.")
    _authorize_order(order, actor_role, stall_id=stall_id)

    if order["status"] == "CANCELLED":
        raise OrderError("A cancelled order cannot be paid.")
    if order["payment_status"] == "PAID":
        return False
    if order["status"] not in {"READY", "COMPLETED"}:
        raise OrderError("Cash payment can be confirmed once the order is ready for pickup.")

    try:
        db.execute(
            "UPDATE orders SET payment_status = 'PAID', updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (order_id,),
        )
        record_paid_sale(order)
        create_notification(
            order["student_id"],
            order_id,
            f"Cash payment of ₱{float(order['total']):,.2f} for order "
            f"{order['order_number']} was recorded.",
        )
        db.commit()
    except Exception:
        db.rollback()
        raise
    return True


# ---------------------------------------------------------------------------
# Sales tracking periods
# ---------------------------------------------------------------------------

def get_open_sales_period(stall_id):
    """Return the open tracking period for a stall, creating one if needed."""
    db = get_db()
    row = db.execute(
        """SELECT * FROM sales_periods
           WHERE stall_id = ? AND status = 'OPEN'
           ORDER BY id DESC LIMIT 1""",
        (stall_id,),
    ).fetchone()
    if row is not None:
        return row

    period_id = db.execute(
        "INSERT INTO sales_periods (stall_id) VALUES (?)", (stall_id,)
    ).lastrowid
    db.commit()
    return db.execute(
        "SELECT * FROM sales_periods WHERE id = ?", (period_id,)
    ).fetchone()


def record_paid_sale(order):
    """Add a paid order's items to the stall's current tracking period."""
    db = get_db()
    period = db.execute(
        """SELECT id FROM sales_periods
           WHERE stall_id = ? AND status = 'OPEN'
           ORDER BY id DESC LIMIT 1""",
        (order["stall_id"],),
    ).fetchone()
    if period is None:
        period_id = db.execute(
            "INSERT INTO sales_periods (stall_id) VALUES (?)", (order["stall_id"],)
        ).lastrowid
    else:
        period_id = period["id"]

    items = db.execute(
        """SELECT product_name, SUM(quantity) AS quantity, SUM(subtotal) AS total
           FROM order_items WHERE order_id = ?
           GROUP BY product_name""",
        (order["id"],),
    ).fetchall()

    total_quantity = 0
    for item in items:
        total_quantity += item["quantity"]
        db.execute(
            """INSERT INTO sales_period_items
                   (period_id, product_name, sale_count, quantity, total)
               VALUES (?, ?, 1, ?, ?)
               ON CONFLICT(period_id, product_name) DO UPDATE SET
                   sale_count = sale_count + 1,
                   quantity = quantity + excluded.quantity,
                   total = total + excluded.total""",
            (period_id, item["product_name"], item["quantity"], item["total"]),
        )

    db.execute(
        """UPDATE sales_periods
           SET total_collected = total_collected + ?,
               total_items = total_items + ?
           WHERE id = ?""",
        (order["total"], total_quantity, period_id),
    )


def start_new_sales_period(stall_id):
    """Close the current record and open a fresh zeroed tracking period."""
    db = get_db()
    db.execute(
        """UPDATE sales_periods
           SET status = 'CLOSED', ended_at = CURRENT_TIMESTAMP
           WHERE stall_id = ? AND status = 'OPEN'""",
        (stall_id,),
    )
    period_id = db.execute(
        "INSERT INTO sales_periods (stall_id) VALUES (?)", (stall_id,)
    ).lastrowid
    db.commit()
    return period_id
