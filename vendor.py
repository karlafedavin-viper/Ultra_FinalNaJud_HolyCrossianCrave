"""Vendor stall management, products, order workflow, and messages."""

from __future__ import annotations

import math
import sqlite3

from flask import (
    Blueprint,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)

from db import get_db
from helpers import (
    delete_image,
    low_stock_products,
    role_required,
    save_image,
    vendor_unread_messages,
)
from services import (
    OrderError,
    VALID_TRANSITIONS,
    change_order_status,
    get_open_sales_period,
    mark_order_paid,
    start_new_sales_period,
)

bp = Blueprint("vendor", __name__, url_prefix="/vendor")


@bp.before_request
def require_approved_vendor():
    """Keep pending and rejected applicants away from vendor tools."""
    if g.user is None or g.user["role"] != "vendor":
        return None
    if request.endpoint in {"vendor.pending", "auth.logout"}:
        return None
    if g.user["approval_status"] != "approved" or g.user["stall_id"] is None:
        return redirect(url_for("vendor.pending"))
    return None


def _vendor_stall_id():
    stall_id = g.user["stall_id"] if g.user else None
    if stall_id is None:
        abort(403)
    return stall_id


def _vendor_order(order_id):
    order = get_db().execute(
        """SELECT o.*, s.name AS stall_name, u.name AS student_name,
                  u.email AS student_email
           FROM orders o
           JOIN stalls s ON s.id = o.stall_id
           JOIN users u ON u.id = o.student_id
           WHERE o.id = ? AND o.stall_id = ?""",
        (order_id, _vendor_stall_id()),
    ).fetchone()
    if order is None:
        abort(404)
    items = get_db().execute(
        "SELECT * FROM order_items WHERE order_id = ? ORDER BY id",
        (order_id,),
    ).fetchall()
    return order, items


@bp.route("/pending")
@role_required("vendor")
def pending():
    return render_template("vendor/pending.html")


@bp.route("/")
@role_required("vendor")
def dashboard():
    stall_id = _vendor_stall_id()
    db = get_db()

    counts = {
        row["status"]: row["count"]
        for row in db.execute(
            """SELECT status, COUNT(*) AS count
               FROM orders WHERE stall_id = ?
               GROUP BY status""",
            (stall_id,),
        ).fetchall()
    }

    pending_orders = db.execute(
        """SELECT o.*, u.name AS student_name,
                  (SELECT COALESCE(SUM(quantity), 0) FROM order_items WHERE order_id = o.id)
                  AS item_count
           FROM orders o JOIN users u ON u.id = o.student_id
           WHERE o.stall_id = ? AND o.status = 'PENDING'
           ORDER BY o.created_at ASC, o.id ASC""",
        (stall_id,),
    ).fetchall()

    recent_orders = db.execute(
        """SELECT o.*, u.name AS student_name,
                  (SELECT COALESCE(SUM(quantity), 0) FROM order_items WHERE order_id = o.id)
                  AS item_count
           FROM orders o JOIN users u ON u.id = o.student_id
           WHERE o.stall_id = ?
           ORDER BY o.created_at DESC, o.id DESC
           LIMIT 8""",
        (stall_id,),
    ).fetchall()

    collected = get_open_sales_period(stall_id)

    messages = db.execute(
        """SELECT m.*, a.name AS admin_name
           FROM messages m
           LEFT JOIN users a ON a.id = m.admin_id
           WHERE m.vendor_id = ?
           ORDER BY m.created_at DESC, m.id DESC
           LIMIT 4""",
        (g.user["id"],),
    ).fetchall()

    return render_template(
        "vendor/dashboard.html",
        stall_id=stall_id,
        counts=counts,
        pending_orders=pending_orders,
        recent_orders=recent_orders,
        low_stock=low_stock_products(stall_id=stall_id, limit=5),
        collected=collected,
        messages=messages,
        unread_messages=vendor_unread_messages(g.user["id"]),
    )


@bp.route("/messages")
@role_required("vendor")
def messages():
    db = get_db()
    rows = db.execute(
        """SELECT m.*, a.name AS admin_name
           FROM messages m
           LEFT JOIN users a ON a.id = m.admin_id
           WHERE m.vendor_id = ?
           ORDER BY m.created_at DESC, m.id DESC""",
        (g.user["id"],),
    ).fetchall()
    db.execute("UPDATE messages SET is_read = 1 WHERE vendor_id = ?", (g.user["id"],))
    db.commit()
    return render_template("vendor/messages.html", messages=rows)


@bp.route("/sales")
@role_required("vendor")
def sales():
    stall_id = _vendor_stall_id()
    db = get_db()
    current = get_open_sales_period(stall_id)

    items = db.execute(
        """SELECT * FROM sales_period_items
           WHERE period_id = ?
           ORDER BY total DESC, product_name""",
        (current["id"],),
    ).fetchall()

    history_rows = db.execute(
        """SELECT * FROM sales_periods
           WHERE stall_id = ? AND status = 'CLOSED'
           ORDER BY ended_at DESC, id DESC""",
        (stall_id,),
    ).fetchall()
    history = []
    for period in history_rows:
        history.append(
            {
                "period": period,
                "items": db.execute(
                    """SELECT * FROM sales_period_items
                       WHERE period_id = ?
                       ORDER BY total DESC, product_name""",
                    (period["id"],),
                ).fetchall(),
            }
        )

    return render_template(
        "vendor/sales.html",
        current=current,
        items=items,
        history=history,
    )


@bp.route("/sales/new", methods=("POST",))
@role_required("vendor")
def sales_new_record():
    start_new_sales_period(_vendor_stall_id())
    flash(
        "Current record saved to Sales History. A new tracking period has started at zero.",
        "success",
    )
    return redirect(url_for("vendor.sales"))


# ---------------------------------------------------------------------------
# Orders
# ---------------------------------------------------------------------------

@bp.route("/orders")
@role_required("vendor")
def orders():
    stall_id = _vendor_stall_id()
    status = request.args.get("status", "").strip().upper()
    valid_statuses = {"PENDING", "PREPARING", "READY", "COMPLETED", "CANCELLED"}
    if status not in valid_statuses:
        status = ""

    sql = """
        SELECT o.*, u.name AS student_name,
               (SELECT COALESCE(SUM(quantity), 0) FROM order_items WHERE order_id = o.id)
               AS item_count
        FROM orders o JOIN users u ON u.id = o.student_id
        WHERE o.stall_id = ?
    """
    params = [stall_id]
    if status:
        sql += " AND o.status = ?"
        params.append(status)
    sql += " ORDER BY CASE WHEN o.status = 'PENDING' THEN 0 ELSE 1 END, o.created_at ASC, o.id ASC"

    order_rows = get_db().execute(sql, params).fetchall()
    return render_template(
        "vendor/orders.html",
        orders=order_rows,
        status=status,
        valid_statuses=sorted(valid_statuses),
    )


@bp.route("/orders/<int:order_id>")
@role_required("vendor")
def order_detail(order_id):
    order, items = _vendor_order(order_id)
    next_statuses = [
        status for status in VALID_TRANSITIONS.get(order["status"], set())
        if order["status"] != "CANCELLED"
    ]
    return render_template(
        "vendor/order_detail.html",
        order=order,
        items=items,
        next_statuses=next_statuses,
    )


@bp.route("/orders/<int:order_id>/status", methods=("POST",))
@role_required("vendor")
def update_status(order_id):
    status = request.form.get("status", "").upper()
    try:
        change_order_status(
            order_id,
            status,
            actor_role="vendor",
            stall_id=_vendor_stall_id(),
        )
    except OrderError as error:
        flash(str(error), "error")
    else:
        flash(f"Order marked as {status.title()}.", "success")
    return redirect(url_for("vendor.order_detail", order_id=order_id))


@bp.route("/orders/<int:order_id>/payment", methods=("POST",))
@role_required("vendor")
def confirm_payment(order_id):
    try:
        changed = mark_order_paid(
            order_id,
            actor_role="vendor",
            stall_id=_vendor_stall_id(),
        )
    except OrderError as error:
        flash(str(error), "error")
    else:
        flash(
            "Cash payment recorded." if changed else "This order is already marked as paid.",
            "success",
        )
    return redirect(url_for("vendor.order_detail", order_id=order_id))


# ---------------------------------------------------------------------------
# Stall profile
# ---------------------------------------------------------------------------

@bp.route("/stall", methods=("GET", "POST"))
@role_required("vendor")
def stall_edit():
    stall_id = _vendor_stall_id()
    db = get_db()
    stall = db.execute("SELECT * FROM stalls WHERE id = ?", (stall_id,)).fetchone()
    if stall is None:
        abort(404)

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()
        is_available = 1 if request.form.get("is_available") else 0
        remove_logo = bool(request.form.get("remove_logo"))
        errors = []

        if len(name) < 2:
            errors.append("Stall name must be at least 2 characters.")
        if len(description) > 200:
            errors.append("Stall description must be 200 characters or fewer.")

        logo = None
        if not errors:
            try:
                logo = save_image(request.files.get("logo"), "stalls", "stall")
            except ValueError as error:
                errors.append(str(error))

        if not errors:
            image = None if remove_logo else (logo or stall["image"])
            try:
                db.execute(
                    """UPDATE stalls
                       SET name = ?, description = ?, image = ?, is_available = ?
                       WHERE id = ?""",
                    (name, description, image, is_available, stall_id),
                )
                db.commit()
            except sqlite3.IntegrityError:
                delete_image(logo)
                errors.append("Another stall is already using that name.")
            else:
                if (logo or remove_logo) and stall["image"]:
                    delete_image(stall["image"])
                flash("Stall details updated.", "success")
                return redirect(url_for("vendor.stall_edit"))

        for error in errors:
            flash(error, "error")

    return render_template("vendor/stall_form.html", stall=stall, form=request.form)


# ---------------------------------------------------------------------------
# Products
# ---------------------------------------------------------------------------

def _validate_product_form(form, existing_id=None):
    values = {
        "name": form.get("name", "").strip(),
        "description": form.get("description", "").strip(),
        "price": None,
        "stock": None,
        "is_active": 1 if form.get("is_active") else 0,
    }
    errors = []

    if len(values["name"]) < 2:
        errors.append("Product name must be at least 2 characters.")

    try:
        values["price"] = round(float(form.get("price", "")), 2)
        if not math.isfinite(values["price"]) or values["price"] < 0:
            errors.append("Price must be a non-negative number.")
    except ValueError:
        errors.append("Price must be a number.")

    try:
        values["stock"] = int(form.get("stock", ""))
        if values["stock"] < 0:
            errors.append("Stock cannot be negative.")
    except ValueError:
        errors.append("Stock must be a whole number.")

    duplicate = None
    if values["name"] and g.user["stall_id"] is not None:
        duplicate = get_db().execute(
            """SELECT id FROM products
               WHERE stall_id = ? AND lower(name) = lower(?) AND id <> ?""",
            (g.user["stall_id"], values["name"], existing_id or -1),
        ).fetchone()
    if duplicate:
        errors.append("Your stall already has a product with this name.")

    return values, errors


@bp.route("/products")
@role_required("vendor")
def products():
    stall_id = _vendor_stall_id()
    product_rows = get_db().execute(
        """SELECT p.* FROM products p
           WHERE p.stall_id = ?
           ORDER BY p.is_active DESC, p.name""",
        (stall_id,),
    ).fetchall()
    return render_template(
        "vendor/products.html",
        products=product_rows,
        low_stock=low_stock_products(stall_id=stall_id, limit=None),
    )


@bp.route("/products/new", methods=("GET", "POST"))
@role_required("vendor")
def product_new():
    stall_id = _vendor_stall_id()
    db = get_db()

    if request.method == "POST":
        values, errors = _validate_product_form(request.form)
        photo = None
        if not errors:
            try:
                photo = save_image(request.files.get("photo"), "products", "product")
            except ValueError as error:
                errors.append(str(error))
        if not errors:
            try:
                db.execute(
                    """INSERT INTO products
                           (stall_id, name, description, price, stock, image, is_active)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (
                        stall_id,
                        values["name"],
                        values["description"],
                        values["price"],
                        values["stock"],
                        photo,
                        values["is_active"],
                    ),
                )
                db.commit()
            except sqlite3.IntegrityError as error:
                db.rollback()
                delete_image(photo)
                errors.append(f"Could not create the product: {error}")
            else:
                flash(f"Added {values['name']} to your menu.", "success")
                return redirect(url_for("vendor.products"))
        for error in errors:
            flash(error, "error")

    return render_template(
        "vendor/product_form.html",
        product=None,
        form=request.form,
    )


@bp.route("/products/<int:product_id>/edit", methods=("GET", "POST"))
@role_required("vendor")
def product_edit(product_id):
    stall_id = _vendor_stall_id()
    db = get_db()
    product = db.execute(
        "SELECT * FROM products WHERE id = ? AND stall_id = ?",
        (product_id, stall_id),
    ).fetchone()
    if product is None:
        abort(404)

    if request.method == "POST":
        values, errors = _validate_product_form(request.form, existing_id=product_id)
        remove_photo = bool(request.form.get("remove_photo"))
        new_photo = None
        if not errors:
            try:
                new_photo = save_image(request.files.get("photo"), "products", "product")
            except ValueError as error:
                errors.append(str(error))
        if not errors:
            image = None if remove_photo else (new_photo or product["image"])
            try:
                db.execute(
                    """UPDATE products
                       SET name = ?, description = ?, price = ?,
                           stock = ?, image = ?, is_active = ?
                       WHERE id = ? AND stall_id = ?""",
                    (
                        values["name"],
                        values["description"],
                        values["price"],
                        values["stock"],
                        image,
                        values["is_active"],
                        product_id,
                        stall_id,
                    ),
                )
                db.commit()
            except sqlite3.IntegrityError as error:
                db.rollback()
                delete_image(new_photo)
                errors.append(f"Could not update the product: {error}")
            else:
                if (new_photo or remove_photo) and product["image"]:
                    delete_image(product["image"])
                flash(f"Updated {values['name']}.", "success")
                return redirect(url_for("vendor.products"))
        for error in errors:
            flash(error, "error")

    return render_template(
        "vendor/product_form.html",
        product=product,
        form=request.form,
    )


@bp.route("/products/<int:product_id>/stock", methods=("POST",))
@role_required("vendor")
def update_stock(product_id):
    stall_id = _vendor_stall_id()
    try:
        stock = int(request.form.get("stock", ""))
    except ValueError:
        flash("Stock must be a whole number.", "error")
        return redirect(url_for("vendor.products"))

    if stock < 0:
        flash("Stock cannot be negative.", "error")
        return redirect(url_for("vendor.products"))

    db = get_db()
    product = db.execute(
        "SELECT id, name FROM products WHERE id = ? AND stall_id = ?",
        (product_id, stall_id),
    ).fetchone()
    if product is None:
        abort(404)

    db.execute("UPDATE products SET stock = ? WHERE id = ?", (stock, product_id))
    db.commit()
    flash(f"Updated {product['name']} stock to {stock}.", "success")
    return redirect(url_for("vendor.products"))


@bp.route("/products/<int:product_id>/toggle", methods=("POST",))
@role_required("vendor")
def toggle_product(product_id):
    stall_id = _vendor_stall_id()
    db = get_db()
    product = db.execute(
        "SELECT id, name, is_active FROM products WHERE id = ? AND stall_id = ?",
        (product_id, stall_id),
    ).fetchone()
    if product is None:
        abort(404)

    new_state = 0 if product["is_active"] else 1
    db.execute("UPDATE products SET is_active = ? WHERE id = ?", (new_state, product_id))
    db.commit()
    flash(
        f"{product['name']} is now {'active' if new_state else 'inactive'}.",
        "success",
    )
    return redirect(url_for("vendor.products"))


@bp.route("/products/<int:product_id>/photo", methods=("POST",))
@role_required("vendor")
def update_product_photo(product_id):
    stall_id = _vendor_stall_id()
    db = get_db()
    product = db.execute(
        "SELECT id, name, image FROM products WHERE id = ? AND stall_id = ?",
        (product_id, stall_id),
    ).fetchone()
    if product is None:
        abort(404)

    remove_photo = bool(request.form.get("remove_photo"))
    try:
        photo = save_image(request.files.get("photo"), "products", "product")
    except ValueError as error:
        flash(str(error), "error")
        return redirect(url_for("vendor.products"))

    if not photo and not remove_photo:
        flash("Choose an image or tick “Remove photo”.", "warning")
        return redirect(url_for("vendor.products"))

    image = None if remove_photo else (photo or product["image"])
    db.execute("UPDATE products SET image = ? WHERE id = ?", (image, product_id))
    db.commit()
    if (photo or remove_photo) and product["image"]:
        delete_image(product["image"])

    flash(f"Updated the photo for {product['name']}.", "success")
    return redirect(url_for("vendor.products"))


@bp.route("/products/<int:product_id>/delete", methods=("POST",))
@role_required("vendor")
def delete_product(product_id):
    stall_id = _vendor_stall_id()
    db = get_db()
    product = db.execute(
        "SELECT * FROM products WHERE id = ? AND stall_id = ?",
        (product_id, stall_id),
    ).fetchone()
    if product is None:
        abort(404)

    referenced = db.execute(
        "SELECT COUNT(*) AS count FROM order_items WHERE product_id = ?", (product_id,)
    ).fetchone()["count"]
    if referenced:
        flash(
            "This product appears in past orders. Deactivate it instead so receipts keep their history.",
            "error",
        )
        return redirect(url_for("vendor.products"))

    db.execute("DELETE FROM products WHERE id = ?", (product_id,))
    db.commit()
    delete_image(product["image"])
    flash(f"Deleted {product['name']}.", "success")
    return redirect(url_for("vendor.products"))
