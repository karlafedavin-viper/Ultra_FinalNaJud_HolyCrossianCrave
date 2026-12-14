"""Student catalog, cart, checkout, orders, and notification routes."""

from __future__ import annotations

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

from cart_utils import (
    get_cart,
    load_cart_lines,
    push_undo,
    restore_snapshot,
    save_cart,
)
from db import get_db
from helpers import cart_item_count, login_required, role_required
from services import OrderError, change_order_status, place_order

bp = Blueprint("student", __name__)


@bp.route("/")
def index():
    if g.user is None:
        return redirect(url_for("auth.login"))
    if g.user["role"] == "vendor":
        return redirect(url_for("vendor.dashboard"))
    if g.user["role"] == "admin":
        return redirect(url_for("admin.dashboard"))
    return redirect(url_for("student.stalls"))


@bp.route("/stalls")
@role_required("student")
def stalls():
    rows = get_db().execute(
        """
        SELECT s.*, COUNT(p.id) AS product_count
        FROM stalls s
        LEFT JOIN products p ON p.stall_id = s.id AND p.is_active = 1
        GROUP BY s.id
        ORDER BY s.is_available DESC, s.name ASC
        """
    ).fetchall()
    return render_template("student/home.html", stalls=rows)


@bp.route("/stalls/<int:stall_id>")
@role_required("student")
def stall_detail(stall_id):
    db = get_db()
    stall = db.execute("SELECT * FROM stalls WHERE id = ?", (stall_id,)).fetchone()
    if stall is None:
        abort(404)

    query = request.args.get("q", "").strip()
    exact = request.args.get("exact") == "1"
    sort_key = request.args.get("sort", "name")
    if sort_key not in {"name", "price_asc", "price_desc"}:
        sort_key = "name"

    sql = """
        SELECT p.*
        FROM products p
        WHERE p.stall_id = ? AND p.is_active = 1
    """
    params = [stall_id]
    sql += " ORDER BY p.id"
    products = db.execute(sql, params).fetchall()

    search_mode = "all products"
    if query:
        if exact:
            wanted = query.casefold()
            products = [p for p in products if p["name"].casefold() == wanted]
            search_mode = "exact name match"
        else:
            needle = query.casefold()
            products = [p for p in products if needle in p["name"].casefold()]
            search_mode = "substring match"

    if sort_key == "price_asc":
        products = sorted(products, key=lambda product: (product["price"], product["name"].casefold()))
    elif sort_key == "price_desc":
        products = sorted(
            products,
            key=lambda product: (product["price"], product["name"].casefold()),
            reverse=True,
        )
    else:
        products = sorted(products, key=lambda product: product["name"].casefold())

    return render_template(
        "student/stall.html",
        stall=stall,
        products=products,
        query=query,
        exact=exact,
        sort_key=sort_key,
        search_mode=search_mode,
        cart=get_cart(),
    )


@bp.route("/cart")
@role_required("student")
def cart():
    cart_state = get_cart()
    lines = load_cart_lines(cart_state)
    subtotal = round(sum(line["subtotal"] for line in lines), 2)
    all_available = all(line["available"] for line in lines) if lines else False
    stall = None
    if cart_state.get("stall_id"):
        stall = get_db().execute(
            "SELECT * FROM stalls WHERE id = ?", (cart_state["stall_id"],)
        ).fetchone()
    return render_template(
        "student/cart.html",
        cart=cart_state,
        lines=lines,
        subtotal=subtotal,
        all_available=all_available,
        stall=stall,
        item_count=cart_item_count(),
    )


@bp.route("/cart/add", methods=("POST",))
@role_required("student")
def cart_add():
    db = get_db()
    try:
        product_id = int(request.form.get("product_id", ""))
        quantity = int(request.form.get("quantity", "1"))
    except ValueError:
        flash("Invalid product or quantity.", "error")
        return redirect(request.referrer or url_for("student.stalls"))

    product = db.execute(
        """SELECT p.*, s.is_available AS stall_available
           FROM products p JOIN stalls s ON s.id = p.stall_id
           WHERE p.id = ?""",
        (product_id,),
    ).fetchone()

    if product is None or not product["is_active"]:
        flash("That product is not available.", "error")
        return redirect(request.referrer or url_for("student.stalls"))
    if not product["stall_available"]:
        flash("That stall is currently unavailable.", "error")
        return redirect(url_for("student.stall_detail", stall_id=product["stall_id"]))

    cart_state = get_cart()
    if cart_state["stall_id"] and cart_state["stall_id"] != product["stall_id"]:
        flash(
            "One checkout can only contain food from one stall. "
            "Clear or undo your current cart before adding from another stall.",
            "warning",
        )
        return redirect(url_for("student.cart"))

    if quantity < 1:
        flash("Quantity must be at least 1.", "error")
        return redirect(url_for("student.stall_detail", stall_id=product["stall_id"]))

    existing = int(cart_state["items"].get(str(product_id), 0))
    new_quantity = existing + quantity
    if new_quantity > product["stock"]:
        flash(
            f"Only {product['stock']} unit(s) of {product['name']} remain in stock.",
            "error",
        )
        return redirect(url_for("student.stall_detail", stall_id=product["stall_id"]))

    push_undo(cart_state)
    cart_state["stall_id"] = product["stall_id"]
    cart_state["items"][str(product_id)] = new_quantity
    save_cart(cart_state)
    flash(f"Added {quantity} × {product['name']} to your cart.", "success")
    return redirect(request.referrer or url_for("student.stall_detail", stall_id=product["stall_id"]))


@bp.route("/cart/update", methods=("POST",))
@role_required("student")
def cart_update():
    try:
        product_id = str(int(request.form.get("product_id", "")))
        quantity = int(request.form.get("quantity", "0"))
    except ValueError:
        flash("Invalid cart update.", "error")
        return redirect(url_for("student.cart"))

    cart_state = get_cart()
    if product_id not in cart_state["items"]:
        flash("That item is not in your cart.", "error")
        return redirect(url_for("student.cart"))

    product = get_db().execute(
        """SELECT p.*, s.is_available AS stall_available
           FROM products p JOIN stalls s ON s.id = p.stall_id
           WHERE p.id = ?""",
        (int(product_id),),
    ).fetchone()
    if product is None:
        flash("Product no longer exists.", "error")
        return redirect(url_for("student.cart"))

    if quantity < 0:
        flash("Quantity cannot be negative.", "error")
        return redirect(url_for("student.cart"))
    if quantity > product["stock"]:
        flash(f"Only {product['stock']} unit(s) remain in stock.", "error")
        return redirect(url_for("student.cart"))

    push_undo(cart_state)
    if quantity == 0:
        cart_state["items"].pop(product_id, None)
        flash(f"Removed {product['name']} from your cart.", "success")
    else:
        cart_state["items"][product_id] = quantity
        flash(f"Updated {product['name']} to quantity {quantity}.", "success")

    if not cart_state["items"]:
        cart_state["stall_id"] = None
    save_cart(cart_state)
    return redirect(url_for("student.cart"))


@bp.route("/cart/undo", methods=("POST",))
@role_required("student")
def cart_undo():
    cart_state = get_cart()
    if not cart_state.get("undo"):
        flash("There is no cart action to undo.", "warning")
        return redirect(url_for("student.cart"))

    previous = cart_state["undo"].pop()
    restore_snapshot(cart_state, previous)
    save_cart(cart_state)
    flash("Restored your previous cart state.", "success")
    return redirect(url_for("student.cart"))


@bp.route("/cart/clear", methods=("POST",))
@role_required("student")
def cart_clear():
    cart_state = get_cart()
    if not cart_state["items"]:
        flash("Your cart is already empty.", "warning")
        return redirect(url_for("student.cart"))

    push_undo(cart_state)
    cart_state["items"] = {}
    cart_state["stall_id"] = None
    save_cart(cart_state)
    flash("Cart cleared. You can still undo this action.", "success")
    return redirect(url_for("student.cart"))


@bp.route("/checkout", methods=("GET", "POST"))
@role_required("student")
def checkout():
    cart_state = get_cart()
    lines = load_cart_lines(cart_state)
    if not lines:
        flash("Your cart is empty. Add a product before checking out.", "warning")
        return redirect(url_for("student.stalls"))

    subtotal = round(sum(line["subtotal"] for line in lines), 2)
    all_available = all(line["available"] for line in lines)
    stall = get_db().execute(
        "SELECT * FROM stalls WHERE id = ?", (cart_state["stall_id"],)
    ).fetchone()
    if stall is None:
        flash("The stall for this cart no longer exists. Please clear your cart and try again.", "error")
        return redirect(url_for("student.cart"))

    if request.method == "POST":
        if not all_available:
            flash("Some items are no longer available. Please update your cart.", "error")
            return redirect(url_for("student.cart"))

        try:
            result = place_order(g.user["id"], cart_state)
        except OrderError as error:
            flash(str(error), "error")
            return redirect(url_for("student.cart"))
        except sqlite3.IntegrityError:
            flash("Checkout could not be completed. Please review your cart and try again.", "error")
            return redirect(url_for("student.cart"))

        # Successful checkout consumes the cart and its undo history.
        save_cart({"stall_id": None, "items": {}, "undo": []})
        flash(f"Order {result['order_number']} placed successfully!", "success")
        return redirect(url_for("student.order_detail", order_id=result["id"]))

    return render_template(
        "student/checkout.html",
        cart=cart_state,
        lines=lines,
        subtotal=subtotal,
        all_available=all_available,
        stall=stall,
    )


@bp.route("/orders")
@role_required("student")
def orders():
    order_rows = get_db().execute(
        """
        SELECT o.*, s.name AS stall_name,
               COALESCE(SUM(oi.quantity), 0) AS item_count
        FROM orders o
        JOIN stalls s ON s.id = o.stall_id
        LEFT JOIN order_items oi ON oi.order_id = o.id
        WHERE o.student_id = ?
        GROUP BY o.id
        ORDER BY o.created_at DESC, o.id DESC
        """,
        (g.user["id"],),
    ).fetchall()
    return render_template("student/orders.html", orders=order_rows)


def _get_student_order(order_id):
    order = get_db().execute(
        """SELECT o.*, s.name AS stall_name, s.description AS stall_description,
                  u.name AS student_name, u.email AS student_email
           FROM orders o
           JOIN stalls s ON s.id = o.stall_id
           JOIN users u ON u.id = o.student_id
           WHERE o.id = ? AND o.student_id = ?""",
        (order_id, g.user["id"]),
    ).fetchone()
    if order is None:
        abort(404)
    items = get_db().execute(
        "SELECT * FROM order_items WHERE order_id = ? ORDER BY id",
        (order_id,),
    ).fetchall()
    return order, items


@bp.route("/orders/<int:order_id>")
@role_required("student")
def order_detail(order_id):
    order, items = _get_student_order(order_id)
    return render_template("student/order_detail.html", order=order, items=items)


@bp.route("/orders/<int:order_id>/receipt")
@role_required("student")
def receipt(order_id):
    order, items = _get_student_order(order_id)
    return render_template("student/receipt.html", order=order, items=items)


@bp.route("/orders/<int:order_id>/cancel", methods=("POST",))
@role_required("student")
def cancel_order(order_id):
    try:
        change_order_status(
            order_id,
            "CANCELLED",
            actor_role="student",
            student_id=g.user["id"],
        )
    except OrderError as error:
        flash(str(error), "error")
    else:
        flash("Your pending order was cancelled and stock was restored.", "success")
    return redirect(url_for("student.order_detail", order_id=order_id))


@bp.route("/notifications")
@login_required
def notifications():
    rows = get_db().execute(
        """SELECT n.*, o.order_number
           FROM notifications n
           LEFT JOIN orders o ON o.id = n.order_id
           WHERE n.user_id = ?
           ORDER BY n.created_at DESC, n.id DESC""",
        (g.user["id"],),
    ).fetchall()
    return render_template("student/notifications.html", notifications=rows)


@bp.route("/notifications/<int:notification_id>/read", methods=("POST",))
@login_required
def mark_notification_read(notification_id):
    db = get_db()
    db.execute(
        "UPDATE notifications SET is_read = 1 WHERE id = ? AND user_id = ?",
        (notification_id, g.user["id"]),
    )
    db.commit()
    return redirect(request.referrer or url_for("student.notifications"))


@bp.route("/notifications/read-all", methods=("POST",))
@login_required
def mark_all_notifications_read():
    db = get_db()
    db.execute(
        "UPDATE notifications SET is_read = 1 WHERE user_id = ?",
        (g.user["id"],),
    )
    db.commit()
    flash("All notifications marked as read.", "success")
    return redirect(request.referrer or url_for("student.notifications"))
