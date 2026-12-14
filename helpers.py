"""Shared route helpers and small template filters."""

from __future__ import annotations

from datetime import datetime, timezone
from functools import wraps
from pathlib import Path
import uuid

from flask import abort, current_app, flash, g, redirect, request, session, url_for
from werkzeug.utils import secure_filename

from db import get_db

IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}


def save_image(file_storage, folder, prefix):
    """Save an uploaded image under static/uploads and return its relative path."""
    if file_storage is None or not file_storage.filename:
        return None

    filename = secure_filename(file_storage.filename)
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in IMAGE_EXTENSIONS:
        raise ValueError("Please choose a PNG, JPG, JPEG, WEBP, or GIF image.")

    target_dir = Path(current_app.config["UPLOAD_FOLDER"]) / folder
    target_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{prefix}-{uuid.uuid4().hex[:12]}.{extension}"
    file_storage.save(target_dir / stored_name)
    return f"uploads/{folder}/{stored_name}"


def delete_image(relative_path):
    """Remove a previously uploaded image, ignoring missing files."""
    if not relative_path or not relative_path.startswith("uploads/"):
        return
    target = Path(current_app.config["UPLOAD_FOLDER"]) / relative_path[len("uploads/"):]
    try:
        target.unlink(missing_ok=True)
    except OSError:
        pass


def login_required(view):
    @wraps(view)
    def wrapped_view(**kwargs):
        if g.user is None:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        return view(**kwargs)

    return wrapped_view


def role_required(*roles):
    """Allow only the listed roles. Unauthenticated users are sent to login."""

    def decorator(view):
        @wraps(view)
        def wrapped_view(**kwargs):
            if g.user is None:
                flash("Please log in to continue.", "warning")
                return redirect(url_for("auth.login", next=request.path))
            if g.user["role"] not in roles:
                abort(403)
            return view(**kwargs)

        return wrapped_view

    return decorator


def dashboard_url(role=None):
    role = role or (g.user["role"] if g.user else None)
    if role == "vendor":
        if g.user is not None and g.user["approval_status"] != "approved":
            return url_for("vendor.pending")
        return url_for("vendor.dashboard")
    if role == "admin":
        return url_for("admin.dashboard")
    if role == "student":
        return url_for("student.stalls")
    return url_for("auth.login")


def pending_applicant_count():
    row = get_db().execute(
        """SELECT COUNT(*) AS count FROM users
           WHERE role = 'vendor' AND approval_status = 'pending'"""
    ).fetchone()
    return row["count"]


def vendor_unread_messages(vendor_id=None):
    if vendor_id is None:
        if g.user is None:
            return 0
        vendor_id = g.user["id"]
    row = get_db().execute(
        "SELECT COUNT(*) AS count FROM messages WHERE vendor_id = ? AND is_read = 0",
        (vendor_id,),
    ).fetchone()
    return row["count"]


def unread_notification_count(user_id=None):
    if user_id is None:
        if g.user is None:
            return 0
        user_id = g.user["id"]
    row = get_db().execute(
        "SELECT COUNT(*) AS count FROM notifications WHERE user_id = ? AND is_read = 0",
        (user_id,),
    ).fetchone()
    return row["count"]


def cart_item_count():
    cart = session.get("cart") or {}
    items = cart.get("items", {})
    return sum(int(quantity) for quantity in items.values()) if isinstance(items, dict) else 0


def low_stock_products(stall_id=None, threshold=5, limit=5):
    """Return active products at or below the stock threshold, ascending by stock."""
    sql = """
        SELECT p.id, p.name, p.stock, p.price, s.name AS stall_name, s.id AS stall_id
        FROM products p
        JOIN stalls s ON s.id = p.stall_id
        WHERE p.is_active = 1 AND p.stock <= ?
    """
    params = [threshold]
    if stall_id is not None:
        sql += " AND p.stall_id = ?"
        params.append(stall_id)
    sql += " ORDER BY p.stock ASC, p.id ASC"

    rows = get_db().execute(sql, params).fetchall()
    return rows if limit is None else rows[:limit]


def peso(value):
    try:
        return f"₱{float(value):,.2f}"
    except (TypeError, ValueError):
        return "₱0.00"


def pretty_datetime(value, include_time=True):
    if not value:
        return "—"
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", ""))
    except ValueError:
        return str(value)
    # SQLite CURRENT_TIMESTAMP stores UTC without an offset. Display it in the
    # server's local timezone so demo timestamps match the canteen's clock.
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    parsed = parsed.astimezone()
    if include_time:
        return parsed.strftime("%b %d, %Y · %I:%M %p")
    return parsed.strftime("%b %d, %Y")


def stall_icon(name):
    """Return a representative emoji for a stall based on its name."""
    normalized = (name or "").casefold()
    for keyword, icon in (
        ("siomai", "🥟"),
        ("sip", "🧋"),
        ("drink", "🧋"),
        ("waffle", "🧇"),
        ("potato", "🍟"),
        ("fries", "🍟"),
        ("chicken", "🍗"),
    ):
        if keyword in normalized:
            return icon
    return "🍽️"


def status_label(status):
    return {
        "PENDING": "Pending",
        "PREPARING": "Preparing",
        "READY": "Ready for pickup",
        "COMPLETED": "Completed",
        "CANCELLED": "Cancelled",
        "UNPAID": "Unpaid",
        "PAID": "Paid",
    }.get(status, status.title() if status else "—")


def status_badge_class(status):
    return {
        "PENDING": "badge-pending",
        "PREPARING": "badge-preparing",
        "READY": "badge-ready",
        "COMPLETED": "badge-completed",
        "CANCELLED": "badge-cancelled",
        "UNPAID": "badge-unpaid",
        "PAID": "badge-paid",
    }.get(status, "badge-neutral")
