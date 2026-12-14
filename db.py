"""SQLite helpers, schema initialisation, and demo seed data."""

from __future__ import annotations

import os
import sqlite3

import click
from flask import current_app, g
from werkzeug.security import generate_password_hash


def get_db():
    """Return one database connection for the current request."""
    if "db" not in g:
        g.db = sqlite3.connect(
            current_app.config["DATABASE"],
            detect_types=sqlite3.PARSE_DECLTYPES,
        )
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """Create all tables, indexes, and constraints described in schema.sql."""
    db = get_db()
    with current_app.open_resource("schema.sql") as schema_file:
        db.executescript(schema_file.read().decode("utf-8"))
    db.commit()


def database_is_initialized():
    """Check whether the users table already exists in the configured DB."""
    path = current_app.config["DATABASE"]
    if not os.path.exists(path):
        return False

    connection = sqlite3.connect(path)
    try:
        row = connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'users'"
        ).fetchone()
        return row is not None
    finally:
        connection.close()


def seed_database():
    """Insert the admin account, five vendor accounts, and a demo catalog.

    Students register through the site. Vendor accounts are pre-approved so the
    five seeded stalls can be managed immediately.

    Returns True when seed data was inserted, or False when the database
    already contains users (so running the command twice is safe).
    """
    db = get_db()

    if db.execute("SELECT 1 FROM users LIMIT 1").fetchone():
        return False

    stalls = [
        ("Siomai Stall", "Steamed siomai, rice bowls, and chili-garlic favorites."),
        ("Fresh Sips", "Milk tea, fruit coolers, and refreshing campus drinks."),
        ("Waffle", "Crisp Belgian waffles with sweet and savory toppings."),
        ("Potato Corner", "Flavored fries shaken fresh in your favorite seasoning."),
        ("Chicken", "Crispy fried chicken, wings, and rice meals."),
    ]
    db.executemany("INSERT INTO stalls (name, description) VALUES (?, ?)", stalls)
    stall_ids = {
        row["name"]: row["id"]
        for row in db.execute("SELECT id, name FROM stalls").fetchall()
    }

    db.execute(
        """INSERT INTO users (name, email, password_hash, role, approval_status)
           VALUES (?, ?, ?, 'admin', 'approved')""",
        (
            "HolyCrossiansCrave Admin",
            "admin@holycrossianscrave.test",
            generate_password_hash("Admin123!"),
        ),
    )

    vendors = [
        ("Mara Lim", "siomai@holycrossianscrave.test", "Siomai123!", "Siomai Stall"),
        ("Liza Reyes", "freshsips@holycrossianscrave.test", "FreshSips123!", "Fresh Sips"),
        ("Ben Tan", "waffle@holycrossianscrave.test", "Waffle123!", "Waffle"),
        ("Paolo Cruz", "potato@holycrossianscrave.test", "Potato123!", "Potato Corner"),
        ("Ana Gomez", "chicken@holycrossianscrave.test", "Chicken123!", "Chicken"),
    ]
    db.executemany(
        """INSERT INTO users
               (name, email, password_hash, role, stall_id, approval_status)
           VALUES (?, ?, ?, 'vendor', ?, 'approved')""",
        [
            (name, email, generate_password_hash(password), stall_ids[stall_name])
            for name, email, password, stall_name in vendors
        ],
    )

    def product(stall, name, description, price, stock):
        return (
            stall_ids[stall],
            name,
            description,
            price,
            stock,
        )

    products = [
        # Siomai Stall
        product("Siomai Stall", "Siomai Rice Bowl", "Steamed siomai over garlic rice with soy-chili dip.", 85.00, 40),
        product("Siomai Stall", "Pork Siomai (4 pcs)", "Classic steamed pork siomai.", 30.00, 40),
        product("Siomai Stall", "Chicken Siomai (4 pcs)", "Steamed chicken siomai.", 30.00, 30),
        product("Siomai Stall", "Chili Garlic Siomai (4 pcs)", "Siomai tossed in chili-garlic sauce.", 35.00, 15),
        product("Siomai Stall", "Siomai Party Pack (12 pcs)", "Twelve pieces for sharing.", 90.00, 8),
        # Fresh Sips
        product("Fresh Sips", "Classic Milk Tea", "Black tea, fresh milk, and brown sugar pearls.", 65.00, 14),
        product("Fresh Sips", "Taro Milk Tea", "Creamy taro blend with chewy pearls.", 70.00, 9),
        product("Fresh Sips", "Calamansi Juice", "Freshly squeezed calamansi with a touch of honey.", 45.00, 2),
        product("Fresh Sips", "Iced Lemon Tea", "House-brewed tea with bright lemon.", 50.00, 20),
        product("Fresh Sips", "Bottled Water", "Chilled 500 ml bottled water.", 20.00, 40),
        # Waffle
        product("Waffle", "Classic Belgian Waffle", "Crisp waffle with butter and maple syrup.", 55.00, 25),
        product("Waffle", "Chocolate Waffle", "Belgian waffle loaded with chocolate sauce.", 65.00, 18),
        product("Waffle", "Strawberry Waffle", "Waffle topped with strawberry compote.", 70.00, 12),
        product("Waffle", "Waffle Sandwich", "Ham and cheese folded in a warm waffle.", 75.00, 8),
        product("Waffle", "Maple Syrup Add-on", "Extra maple syrup for dipping.", 15.00, 30),
        # Potato Corner
        product("Potato Corner", "Regular Fries", "Crispy fries with your choice of flavor.", 45.00, 40),
        product("Potato Corner", "Large Fries", "Bigger basket of flavored fries.", 70.00, 30),
        product("Potato Corner", "Cheese Fries", "Fries tossed in rich cheese powder.", 65.00, 20),
        product("Potato Corner", "Barbecue Fries", "Smoky barbecue-seasoned fries.", 60.00, 15),
        product("Potato Corner", "Sour Cream Fries", "Tangy sour cream and onion fries.", 60.00, 10),
        # Chicken
        product("Chicken", "1-pc Fried Chicken", "Crispy fried chicken with gravy.", 65.00, 30),
        product("Chicken", "2-pc Fried Chicken", "Two pieces with gravy and rice.", 120.00, 20),
        product("Chicken", "Chicken Wings (6 pcs)", "Six wings tossed in your favorite sauce.", 150.00, 10),
        product("Chicken", "Chicken Rice Meal", "Fried chicken over garlic rice with gravy.", 85.00, 15),
        product("Chicken", "Gravy Rice", "Steamed rice with savory gravy.", 25.00, 40),
    ]
    db.executemany(
        "INSERT INTO products (stall_id, name, description, price, stock) VALUES (?, ?, ?, ?, ?)",
        products,
    )

    # Every seeded stall starts with an open tracking period so vendors see a
    # zeroed record instead of a missing one.
    db.executemany(
        "INSERT INTO sales_periods (stall_id) VALUES (?)",
        [(stall_id,) for stall_id in stall_ids.values()],
    )

    db.commit()
    return True


@click.command("init-db")
@click.option("--seed/--no-seed", default=True, help="Insert demo data after creating tables.")
def init_db_command(seed):
    """Create a fresh database, optionally with demo accounts and products."""
    init_db()
    seeded = seed_database() if seed else False
    click.echo("Database initialised." + (" Demo data inserted." if seeded else ""))


def init_app(app):
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
