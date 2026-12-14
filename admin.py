"""Administrator oversight: applicants, stalls, users, and orders."""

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
from werkzeug.security import generate_password_hash

from auth import EMAIL_PATTERN
from db import get_db
from helpers import delete_image, low_stock_products, role_required
from services import OrderError, change_order_status, mark_order_paid

bp = Blueprint("admin", __name__, url_prefix="/admin")

ORDER_STATUSES = ("PENDING", "PREPARING", "READY", "COMPLETED", "CANCELLED")


@bp.route("/")
@role_required("admin")
def dashboard():
    db = get_db()

    user_counts = {
        row["role"]: row["count"]
        for row in db.execute(
            "SELECT role, COUNT(*) AS count FROM users GROUP BY role"
        ).fetchall()
    }
    order_counts = {
        row["status"]: row["count"]
        for row in db.execute(
            "SELECT status, COUNT(*) AS count FROM orders GROUP BY status"
        ).fetchall()
    }
    pending_applicants = db.execute(
        "SELECT COUNT(*) AS count FROM users WHERE role = 'vendor' AND approval_status = 'pending'"
    ).fetchone()["count"]
    stall_count = db.execute("SELECT COUNT(*) AS count FROM stalls").fetchone()["count"]
    product_count = db.execute(
        "SELECT COUNT(*) AS count FROM products WHERE is_active = 1"
    ).fetchone()["count"]

    recent_orders = db.execute(
        """SELECT o.*, s.name AS stall_name, u.name AS student_name
           FROM orders o
           JOIN stalls s ON s.id = o.stall_id
           JOIN users u ON u.id = o.student_id
           ORDER BY o.created_at DESC, o.id DESC
           LIMIT 8"""
    ).fetchall()

    return render_template(
        "admin/dashboard.html",
        user_counts=user_counts,
        order_counts=order_counts,
        pending_applicants=pending_applicants,
        stall_count=stall_count,
        product_count=product_count,
        recent_orders=recent_orders,
        low_stock=low_stock_products(limit=8),
    )


# ---------------------------------------------------------------------------
# Vendor applicants and stall oversight
# ---------------------------------------------------------------------------

@bp.route("/applicants")
@role_required("admin")
def applicants():
    db = get_db()
    pending = db.execute(
        """SELECT * FROM users
           WHERE role = 'vendor' AND approval_status = 'pending'
           ORDER BY created_at ASC, id ASC"""
    ).fetchall()
    rejected = db.execute(
        """SELECT * FROM users
           WHERE role = 'vendor' AND approval_status = 'rejected'
           ORDER BY created_at DESC, id DESC"""
    ).fetchall()
    return render_template(
        "admin/applicants.html",
        pending=pending,
        rejected=rejected,
    )


@bp.route("/stalls")
@role_required("admin")
def stalls():
    stalls = get_db().execute(
        """SELECT s.*,
                  u.id AS vendor_id, u.name AS vendor_name, u.email AS vendor_email,
                  (SELECT COUNT(*) FROM products p WHERE p.stall_id = s.id) AS product_count,
                  (SELECT COUNT(*) FROM orders o WHERE o.stall_id = s.id) AS order_count
           FROM stalls s
           LEFT JOIN users u
             ON u.stall_id = s.id AND u.role = 'vendor' AND u.approval_status = 'approved'
           ORDER BY s.name"""
    ).fetchall()
    return render_template("admin/stalls.html", stalls=stalls)


@bp.route("/applicants/<int:user_id>/approve", methods=("POST",))
@role_required("admin")
def approve_applicant(user_id):
    db = get_db()
    applicant = db.execute(
        """SELECT * FROM users
           WHERE id = ? AND role = 'vendor' AND approval_status = 'pending'""",
        (user_id,),
    ).fetchone()
    if applicant is None:
        abort(404)

    requested_name = (applicant["requested_stall_name"] or "").strip()
    if len(requested_name) < 2:
        requested_name = f"{applicant['name']} Stall"
    requested_description = (
        applicant["requested_stall_description"] or ""
    ).strip()[:200]

    existing = db.execute(
        "SELECT * FROM stalls WHERE lower(name) = lower(?)",
        (requested_name,),
    ).fetchone()

    if existing is not None:
        occupied = db.execute(
            """SELECT id FROM users
               WHERE stall_id = ? AND role = 'vendor'
                 AND approval_status = 'approved' AND id <> ?""",
            (existing["id"], user_id),
        ).fetchone()
        if occupied is not None:
            flash(
                "A stall with that name is already managed by another vendor. "
                "Reject this application or ask the vendor to use a different stall name.",
                "error",
            )
            return redirect(url_for("admin.applicants"))
        stall_id = existing["id"]
        if requested_description:
            db.execute(
                "UPDATE stalls SET description = ? WHERE id = ?",
                (requested_description, stall_id),
            )
    else:
        try:
            cursor = db.execute(
                "INSERT INTO stalls (name, description) VALUES (?, ?)",
                (requested_name, requested_description),
            )
            stall_id = cursor.lastrowid
        except sqlite3.IntegrityError:
            flash("A stall with that name already exists. Please try again.", "error")
            return redirect(url_for("admin.applicants"))

    db.execute(
        """UPDATE users SET approval_status = 'approved', stall_id = ?
           WHERE id = ?""",
        (stall_id, user_id),
    )
    db.commit()
    flash(f"Approved {applicant['name']} for {requested_name}.", "success")
    return redirect(url_for("admin.applicants"))


@bp.route("/applicants/<int:user_id>/reject", methods=("POST",))
@role_required("admin")
def reject_applicant(user_id):
    db = get_db()
    applicant = db.execute(
        "SELECT * FROM users WHERE id = ? AND role = 'vendor'",
        (user_id,),
    ).fetchone()
    if applicant is None:
        abort(404)

    db.execute(
        """UPDATE users SET approval_status = 'rejected', stall_id = NULL
           WHERE id = ?""",
        (user_id,),
    )
    db.commit()
    flash(f"Rejected the vendor application from {applicant['name']}.", "success")
    return redirect(url_for("admin.applicants"))


@bp.route("/stalls/<int:stall_id>")
@role_required("admin")
def stall_detail(stall_id):
    db = get_db()
    stall = db.execute("SELECT * FROM stalls WHERE id = ?", (stall_id,)).fetchone()
    if stall is None:
        abort(404)

    vendor = db.execute(
        """SELECT * FROM users
           WHERE stall_id = ? AND role = 'vendor' AND approval_status = 'approved'
           ORDER BY id LIMIT 1""",
        (stall_id,),
    ).fetchone()
    products = db.execute(
        """SELECT p.* FROM products p
           WHERE p.stall_id = ?
           ORDER BY p.is_active DESC, p.name""",
        (stall_id,),
    ).fetchall()
    messages = []
    if vendor is not None:
        messages = db.execute(
            """SELECT m.*, a.name AS admin_name
               FROM messages m
               LEFT JOIN users a ON a.id = m.admin_id
               WHERE m.vendor_id = ?
               ORDER BY m.created_at DESC, m.id DESC
               LIMIT 6""",
            (vendor["id"],),
        ).fetchall()

    return render_template(
        "admin/stall_detail.html",
        stall=stall,
        vendor=vendor,
        products=products,
        messages=messages,
    )


@bp.route("/stalls/<int:stall_id>/message", methods=("POST",))
@role_required("admin")
def message_vendor(stall_id):
    db = get_db()
    stall = db.execute("SELECT * FROM stalls WHERE id = ?", (stall_id,)).fetchone()
    if stall is None:
        abort(404)

    vendor = db.execute(
        """SELECT * FROM users
           WHERE stall_id = ? AND role = 'vendor' AND approval_status = 'approved'
           ORDER BY id LIMIT 1""",
        (stall_id,),
    ).fetchone()
    body = request.form.get("message", "").strip()

    if vendor is None:
        flash("This stall does not have an approved vendor yet.", "error")
    elif not body:
        flash("Write a message before sending it.", "error")
    else:
        db.execute(
            "INSERT INTO messages (vendor_id, admin_id, body) VALUES (?, ?, ?)",
            (vendor["id"], g.user["id"], body),
        )
        db.commit()
        flash(f"Message sent to {vendor['name']}.", "success")

    return redirect(url_for("admin.stall_detail", stall_id=stall_id))


@bp.route("/stalls/<int:stall_id>/delete", methods=("POST",))
@role_required("admin")
def stall_delete(stall_id):
    db = get_db()
    stall = db.execute("SELECT * FROM stalls WHERE id = ?", (stall_id,)).fetchone()
    if stall is None:
        abort(404)

    order_count = db.execute(
        "SELECT COUNT(*) AS count FROM orders WHERE stall_id = ?", (stall_id,)
    ).fetchone()["count"]
    if order_count:
        flash(
            "This stall has order history and cannot be deleted. Keep it so receipts stay correct.",
            "error",
        )
        return redirect(url_for("admin.stall_detail", stall_id=stall_id))

    db.execute(
        """UPDATE users SET stall_id = NULL, approval_status = 'rejected'
           WHERE stall_id = ? AND role = 'vendor'""",
        (stall_id,),
    )
    db.execute("DELETE FROM stalls WHERE id = ?", (stall_id,))
    db.commit()
    delete_image(stall["image"])
    flash(f"Deleted stall {stall['name']}. Any assigned vendor was unlinked.", "success")
    return redirect(url_for("admin.stalls"))


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------

@bp.route("/users")
@role_required("admin")
def users():
    role_filter = request.args.get("role", "all")
    if role_filter not in {"all", "student", "vendor"}:
        role_filter = "all"

    sql = """SELECT u.*, s.name AS stall_name,
                    (SELECT COUNT(*) FROM orders o WHERE o.student_id = u.id) AS order_count
             FROM users u
             LEFT JOIN stalls s ON s.id = u.stall_id"""
    params = []
    if role_filter != "all":
        sql += " WHERE u.role = ?"
        params.append(role_filter)
    sql += " ORDER BY u.role, u.name"

    rows = get_db().execute(sql, params).fetchall()
    counts = {
        row["role"]: row["count"]
        for row in get_db().execute(
            "SELECT role, COUNT(*) AS count FROM users GROUP BY role"
        ).fetchall()
    }
    return render_template(
        "admin/users.html",
        users=rows,
        role_filter=role_filter,
        counts=counts,
        total_count=sum(counts.values()),
    )


def _stall_options():
    return get_db().execute(
        "SELECT id, name, is_available FROM stalls ORDER BY name"
    ).fetchall()


def _validate_user_form(form, existing_id=None):
    name = form.get("name", "").strip()
    email = form.get("email", "").strip().lower()
    role = form.get("role", "student")
    stall_raw = form.get("stall_id", "").strip()
    password = form.get("password", "")
    errors = []

    if len(name) < 2:
        errors.append("Name must be at least 2 characters.")
    if not EMAIL_PATTERN.match(email):
        errors.append("Enter a valid email address.")
    if role not in {"student", "vendor", "admin"}:
        errors.append("Choose a valid role.")
    if existing_id is None and len(password) < 8:
        errors.append("A password of at least 8 characters is required.")
    if password and len(password) < 8:
        errors.append("A new password must be at least 8 characters.")

    stall_id = None
    if role == "vendor":
        try:
            stall_id = int(stall_raw)
        except ValueError:
            errors.append("Vendor accounts must be linked to a stall.")
        else:
            exists = get_db().execute(
                "SELECT 1 FROM stalls WHERE id = ?", (stall_id,)
            ).fetchone()
            if exists is None:
                errors.append("The selected stall does not exist.")

    if existing_id is not None and g.user["id"] == existing_id and role != "admin":
        errors.append("You cannot remove your own administrator role.")

    duplicate = get_db().execute(
        "SELECT id FROM users WHERE email = ? AND id <> ?",
        (email, existing_id or -1),
    ).fetchone()
    if duplicate:
        errors.append("An account with that email already exists.")

    return {
        "name": name,
        "email": email,
        "role": role,
        "stall_id": stall_id,
        "password": password,
    }, errors


@bp.route("/users/<int:user_id>/edit", methods=("GET", "POST"))
@role_required("admin")
def user_edit(user_id):
    db = get_db()
    user = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if user is None:
        abort(404)

    if request.method == "POST":
        values, errors = _validate_user_form(request.form, existing_id=user_id)
        if not errors:
            try:
                if values["password"]:
                    db.execute(
                        """UPDATE users
                           SET name = ?, email = ?, role = ?, stall_id = ?, password_hash = ?
                           WHERE id = ?""",
                        (
                            values["name"],
                            values["email"],
                            values["role"],
                            values["stall_id"],
                            generate_password_hash(values["password"]),
                            user_id,
                        ),
                    )
                else:
                    db.execute(
                        """UPDATE users SET name = ?, email = ?, role = ?, stall_id = ?
                           WHERE id = ?""",
                        (
                            values["name"],
                            values["email"],
                            values["role"],
                            values["stall_id"],
                            user_id,
                        ),
                    )
                db.commit()
            except sqlite3.IntegrityError:
                errors.append("Could not update the account. Check the role and stall assignment.")
            else:
                flash(f"Updated account for {values['name']}.", "success")
                return redirect(url_for("admin.users"))

        for error in errors:
            flash(error, "error")

    return render_template(
        "admin/user_form.html",
        user=user,
        stalls=_stall_options(),
        form=request.form,
    )


@bp.route("/users/<int:user_id>/delete", methods=("POST",))
@role_required("admin")
def user_delete(user_id):
    if user_id == g.user["id"]:
        flash("You cannot delete your own administrator account.", "error")
        return redirect(url_for("admin.users"))

    db = get_db()
    user = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if user is None:
        abort(404)

    order_count = db.execute(
        "SELECT COUNT(*) AS count FROM orders WHERE student_id = ?", (user_id,)
    ).fetchone()["count"]
    if order_count:
        flash(
            "This student has order history and cannot be deleted. Keep the account for records.",
            "error",
        )
        return redirect(url_for("admin.users"))

    db.execute("DELETE FROM users WHERE id = ?", (user_id,))
    db.commit()
    flash(f"Deleted account for {user['name']}.", "success")
    return redirect(url_for("admin.users"))


# ---------------------------------------------------------------------------
# Orders (monitor and override)
# ---------------------------------------------------------------------------

@bp.route("/orders")
@role_required("admin")
def orders():
    status = request.args.get("status", "").strip().upper()
    if status not in ORDER_STATUSES:
        status = ""
    stall_filter = request.args.get("stall", type=int)

    sql = """
        SELECT o.*, s.name AS stall_name, u.name AS student_name,
               (SELECT COALESCE(SUM(quantity), 0) FROM order_items WHERE order_id = o.id)
               AS item_count
        FROM orders o
        JOIN stalls s ON s.id = o.stall_id
        JOIN users u ON u.id = o.student_id
        WHERE 1 = 1
    """
    params = []
    if status:
        sql += " AND o.status = ?"
        params.append(status)
    if stall_filter:
        sql += " AND o.stall_id = ?"
        params.append(stall_filter)
    sql += " ORDER BY o.created_at DESC, o.id DESC"
    order_rows = get_db().execute(sql, params).fetchall()

    return render_template(
        "admin/orders.html",
        orders=order_rows,
        status=status,
        stalls=_stall_options(),
        stall_filter=stall_filter,
        order_statuses=ORDER_STATUSES,
    )


@bp.route("/orders/<int:order_id>")
@role_required("admin")
def order_detail(order_id):
    order = get_db().execute(
        """SELECT o.*, s.name AS stall_name, u.name AS student_name,
                  u.email AS student_email
           FROM orders o
           JOIN stalls s ON s.id = o.stall_id
           JOIN users u ON u.id = o.student_id
           WHERE o.id = ?""",
        (order_id,),
    ).fetchone()
    if order is None:
        abort(404)
    items = get_db().execute(
        "SELECT * FROM order_items WHERE order_id = ? ORDER BY id", (order_id,)
    ).fetchall()
    return render_template(
        "admin/order_detail.html",
        order=order,
        items=items,
        valid_transitions={
            "PENDING": ("PREPARING", "CANCELLED"),
            "PREPARING": ("READY", "CANCELLED"),
            "READY": ("COMPLETED",),
            "COMPLETED": (),
            "CANCELLED": (),
        },
    )


@bp.route("/orders/<int:order_id>/status", methods=("POST",))
@role_required("admin")
def order_status(order_id):
    status = request.form.get("status", "").upper()
    try:
        change_order_status(order_id, status, actor_role="admin")
    except OrderError as error:
        flash(str(error), "error")
    else:
        flash(f"Order marked as {status.title()}.", "success")
    return redirect(url_for("admin.order_detail", order_id=order_id))


@bp.route("/orders/<int:order_id>/payment", methods=("POST",))
@role_required("admin")
def order_payment(order_id):
    try:
        changed = mark_order_paid(order_id, actor_role="admin")
    except OrderError as error:
        flash(str(error), "error")
    else:
        flash("Payment recorded." if changed else "Order is already paid.", "success")
    return redirect(url_for("admin.order_detail", order_id=order_id))
