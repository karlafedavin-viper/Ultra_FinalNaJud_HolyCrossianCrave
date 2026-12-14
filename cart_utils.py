"""Session-backed cart helpers.

The cart is stored in the Flask session as::

    {
        "stall_id": 1,
        "items": {"12": 2, "14": 1},   # product ID -> quantity
        "undo": [ {previous snapshot}, ... ]
    }

Every successful cart change saves a snapshot, and undo restores the latest one.
"""

from __future__ import annotations

from flask import session

from db import get_db

MAX_UNDO_SNAPSHOTS = 25


def blank_cart():
    return {"stall_id": None, "items": {}, "undo": []}


def get_cart():
    raw = session.get("cart")
    if not isinstance(raw, dict):
        return blank_cart()

    items = {}
    raw_items = raw.get("items")
    if isinstance(raw_items, dict):
        for product_id, quantity in raw_items.items():
            try:
                product_id = str(int(product_id))
                quantity = int(quantity)
            except (TypeError, ValueError):
                continue
            if quantity > 0:
                items[product_id] = quantity

    undo = raw.get("undo")
    if not isinstance(undo, list):
        undo = []

    try:
        stall_id = int(raw.get("stall_id")) if raw.get("stall_id") else None
    except (TypeError, ValueError):
        stall_id = None

    return {"stall_id": stall_id if items else None, "items": items, "undo": undo[-MAX_UNDO_SNAPSHOTS:]}


def save_cart(cart):
    session["cart"] = cart
    session.modified = True


def snapshot(cart):
    return {
        "stall_id": cart.get("stall_id"),
        "items": dict(cart.get("items", {})),
    }


def push_undo(cart):
    undo = list(cart.get("undo", []))
    undo.append(snapshot(cart))
    cart["undo"] = undo[-MAX_UNDO_SNAPSHOTS:]


def restore_snapshot(cart, saved):
    cart["stall_id"] = saved.get("stall_id")
    cart["items"] = dict(saved.get("items", {}))


def load_cart_lines(cart):
    """Fetch current product records for the cart."""
    items = cart.get("items", {})
    if not items:
        return []

    product_ids = []
    for product_id in items:
        try:
            product_ids.append(int(product_id))
        except (TypeError, ValueError):
            continue

    if not product_ids:
        return []

    placeholders = ",".join("?" for _ in product_ids)
    rows = get_db().execute(
        f"""
        SELECT p.*, s.name AS stall_name, s.is_available AS stall_available
        FROM products p
        JOIN stalls s ON s.id = p.stall_id
        WHERE p.id IN ({placeholders})
        """,
        product_ids,
    ).fetchall()

    lookup = {str(row["id"]): dict(row) for row in rows}
    lines = []

    for product_id, quantity in items.items():
        product = lookup.get(str(product_id))
        if product is None:
            lines.append(
                {
                    "product": None,
                    "product_id": product_id,
                    "quantity": quantity,
                    "subtotal": 0.0,
                    "available": False,
                    "reason": "Product is no longer available.",
                }
            )
            continue

        available = bool(product["is_active"]) and bool(product["stall_available"])
        if not available:
            reason = "Product or stall is unavailable."
        elif product["stock"] < quantity:
            reason = f"Only {product['stock']} left in stock."
            available = False
        else:
            reason = ""

        lines.append(
            {
                "product": product,
                "product_id": str(product["id"]),
                "quantity": quantity,
                "subtotal": round(float(product["price"]) * quantity, 2),
                "available": available,
                "reason": reason,
            }
        )

    return lines
