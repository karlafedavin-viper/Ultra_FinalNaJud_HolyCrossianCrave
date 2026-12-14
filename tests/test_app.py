"""HolyCrossiansCrave integration tests.

Run with:
    .venv/bin/python -m unittest discover -s tests -v
"""

from __future__ import annotations

import io
import os
import tempfile
import unittest

from werkzeug.security import generate_password_hash

from app import create_app
from db import get_db
from services import OrderError, place_order


class HolyCrossiansCraveBase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test.sqlite")
        self.upload_dir = os.path.join(self.temp_dir.name, "uploads")
        self.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test-secret",
                "DATABASE": self.db_path,
                "UPLOAD_FOLDER": self.upload_dir,
                "AUTO_INIT": True,
            }
        )
        self.client = self.app.test_client()

        # The seed contains the admin account, five approved vendor accounts,
        # the demo catalog, and one open sales period per stall.
        self.student_email = "student@holycrossianscrave.test"
        self.student_password = "Student123!"
        self.siomai_email = "siomai@holycrossianscrave.test"
        self.siomai_password = "Siomai123!"
        self.sips_email = "freshsips@holycrossianscrave.test"
        self.sips_password = "FreshSips123!"
        self.admin_email = "admin@holycrossianscrave.test"
        self.admin_password = "Admin123!"

        self.create_user(
            "Alex Dela Cruz", self.student_email, self.student_password, "student"
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    # -- helpers ---------------------------------------------------------

    def create_user(
        self,
        name,
        email,
        password,
        role,
        stall_id=None,
        approval_status="approved",
        requested_stall_name=None,
        requested_stall_description=None,
    ):
        with self.app.app_context():
            db = get_db()
            cursor = db.execute(
                """INSERT INTO users
                       (name, email, password_hash, role, stall_id, approval_status,
                        requested_stall_name, requested_stall_description)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    name,
                    email,
                    generate_password_hash(password),
                    role,
                    stall_id,
                    approval_status,
                    requested_stall_name,
                    requested_stall_description,
                ),
            )
            db.commit()
            return cursor.lastrowid

    def login(self, email, password):
        return self.client.post(
            "/login",
            data={"email": email, "password": password},
            follow_redirects=True,
        )

    def logout(self):
        return self.client.post("/logout", follow_redirects=True)

    def db_one(self, sql, params=()):
        with self.app.app_context():
            return get_db().execute(sql, params).fetchone()

    def db_all(self, sql, params=()):
        with self.app.app_context():
            return get_db().execute(sql, params).fetchall()

    def db_execute(self, sql, params=()):
        with self.app.app_context():
            db = get_db()
            cursor = db.execute(sql, params)
            db.commit()
            return cursor

    def add_to_cart(self, product_id, quantity=1):
        return self.client.post(
            "/cart/add",
            data={"product_id": str(product_id), "quantity": str(quantity)},
            follow_redirects=True,
        )

    def place_test_order(self, product_id=1, quantity=2):
        self.logout()
        self.login(self.student_email, self.student_password)
        self.add_to_cart(product_id, quantity)
        response = self.client.post("/checkout", follow_redirects=False)
        self.assertEqual(response.status_code, 302)
        order = self.db_one("SELECT * FROM orders ORDER BY id DESC LIMIT 1")
        self.assertIsNotNone(order)
        return order

    def mark_ready_and_paid(self, order, vendor_email=None, vendor_password=None):
        self.logout()
        self.login(vendor_email or self.siomai_email, vendor_password or self.siomai_password)
        self.client.post(
            f"/vendor/orders/{order['id']}/status",
            data={"status": "PREPARING"},
            follow_redirects=True,
        )
        self.client.post(
            f"/vendor/orders/{order['id']}/status",
            data={"status": "READY"},
            follow_redirects=True,
        )
        response = self.client.post(
            f"/vendor/orders/{order['id']}/payment",
            follow_redirects=True,
        )
        self.assertIn(b"Cash payment recorded", response.data)

    def image_upload(self, filename="photo.png"):
        return (io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"test-image"), filename)

    def stored_path(self, relative_path):
        return os.path.join(self.upload_dir, relative_path[len("uploads/"):])

    # -- authentication / authorization ---------------------------------

    def test_seeded_vendor_accounts_can_log_in(self):
        vendors = [
            (self.siomai_email, self.siomai_password),
            (self.sips_email, self.sips_password),
            ("waffle@holycrossianscrave.test", "Waffle123!"),
            ("potato@holycrossianscrave.test", "Potato123!"),
            ("chicken@holycrossianscrave.test", "Chicken123!"),
        ]
        for email, password in vendors:
            response = self.login(email, password)
            self.assertEqual(response.status_code, 200)
            self.assertIn(b"Money collected", response.data)
            self.logout()

    def test_login_and_role_dashboards(self):
        response = self.login(self.student_email, self.student_password)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Choose your stall", response.data)

        self.logout()
        response = self.login(self.siomai_email, self.siomai_password)
        self.assertIn(b"Money collected", response.data)

        self.logout()
        response = self.login(self.admin_email, self.admin_password)
        self.assertIn(b"System overview", response.data)

    def test_invalid_login_is_rejected(self):
        response = self.login(self.student_email, "wrong-password")
        self.assertIn(b"Incorrect email or password", response.data)

    def test_registration_and_duplicate_email(self):
        response = self.client.post(
            "/register",
            data={
                "name": "New Student",
                "email": "new.student@holycrossianscrave.test",
                "role": "student",
                "password": "Password123!",
                "confirm_password": "Password123!",
            },
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Choose your stall", response.data)
        user = self.db_one(
            "SELECT * FROM users WHERE email = ?",
            ("new.student@holycrossianscrave.test",),
        )
        self.assertEqual(user["role"], "student")
        self.assertEqual(user["approval_status"], "approved")
        self.assertNotEqual(user["password_hash"], "Password123!")

        self.logout()
        response = self.client.post(
            "/register",
            data={
                "name": "Duplicate",
                "email": "new.student@holycrossianscrave.test",
                "role": "student",
                "password": "Password123!",
                "confirm_password": "Password123!",
            },
            follow_redirects=True,
        )
        self.assertIn(b"already exists", response.data)

    def test_vendor_registration_requires_stall_name_and_description(self):
        response = self.client.post(
            "/register",
            data={
                "name": "Nina Vendor",
                "email": "nina@holycrossianscrave.test",
                "role": "vendor",
                "stall_name": "Noodle Hub",
                "stall_description": "",
                "password": "Password123!",
                "confirm_password": "Password123!",
            },
            follow_redirects=True,
        )
        self.assertIn(b"short description", response.data)
        self.assertIsNone(
            self.db_one(
                "SELECT * FROM users WHERE email = ?",
                ("nina@holycrossianscrave.test",),
            )
        )

        response = self.client.post(
            "/register",
            data={
                "name": "Nina Vendor",
                "email": "nina@holycrossianscrave.test",
                "role": "vendor",
                "stall_name": "Noodle Hub",
                "stall_description": "x" * 201,
                "password": "Password123!",
                "confirm_password": "Password123!",
            },
            follow_redirects=True,
        )
        self.assertIn(b"200 characters or fewer", response.data)

    def test_vendor_registration_requires_admin_approval(self):
        description = "Hand-pulled noodles and hearty broths."
        response = self.client.post(
            "/register",
            data={
                "name": "Nina Vendor",
                "email": "nina@holycrossianscrave.test",
                "role": "vendor",
                "stall_name": "Noodle Hub",
                "stall_description": description,
                "password": "Password123!",
                "confirm_password": "Password123!",
            },
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Waiting for admin approval", response.data)

        applicant = self.db_one(
            "SELECT * FROM users WHERE email = ?",
            ("nina@holycrossianscrave.test",),
        )
        self.assertEqual(applicant["approval_status"], "pending")
        self.assertIsNone(applicant["stall_id"])
        self.assertEqual(applicant["requested_stall_name"], "Noodle Hub")
        self.assertEqual(applicant["requested_stall_description"], description)

        # Pending vendors cannot reach the vendor workspace.
        response = self.client.get("/vendor/", follow_redirects=True)
        self.assertIn(b"Waiting for admin approval", response.data)

        self.logout()
        self.login(self.admin_email, self.admin_password)
        response = self.client.get("/admin/applicants")
        self.assertIn(b"Noodle Hub", response.data)
        self.assertIn(b"Nina Vendor", response.data)
        self.assertIn(description.encode(), response.data)
        self.assertIn(b"1 pending", response.data)

        response = self.client.post(
            f"/admin/applicants/{applicant['id']}/approve", follow_redirects=True
        )
        self.assertIn(b"Approved Nina Vendor", response.data)

        approved = self.db_one("SELECT * FROM users WHERE id = ?", (applicant["id"],))
        self.assertEqual(approved["approval_status"], "approved")
        self.assertIsNotNone(approved["stall_id"])
        stall = self.db_one("SELECT * FROM stalls WHERE id = ?", (approved["stall_id"],))
        self.assertEqual(stall["name"], "Noodle Hub")
        self.assertEqual(stall["description"], description)

        self.logout()
        response = self.login("nina@holycrossianscrave.test", "Password123!")
        self.assertIn(b"Noodle Hub", response.data)
        self.assertIn(b"Money collected", response.data)

    def test_role_access_is_enforced(self):
        self.login(self.student_email, self.student_password)
        self.assertEqual(self.client.get("/admin/").status_code, 403)
        self.assertEqual(self.client.get("/vendor/").status_code, 403)

        self.logout()
        self.login(self.siomai_email, self.siomai_password)
        self.assertEqual(self.client.get("/admin/").status_code, 403)
        self.assertEqual(self.client.get("/stalls").status_code, 403)

    def test_vendor_cannot_view_another_stalls_order(self):
        order = self.place_test_order(product_id=1)
        self.logout()
        self.login(self.sips_email, self.sips_password)
        response = self.client.get(f"/vendor/orders/{order['id']}")
        self.assertEqual(response.status_code, 404)

    # -- catalog / cart --------------------------------------------------

    def test_stall_catalog_and_exact_search(self):
        self.login(self.student_email, self.student_password)
        response = self.client.get("/stalls/1")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Siomai Rice Bowl", response.data)
        self.assertNotIn(b"Menu categories", response.data)

        response = self.client.get("/stalls/1?q=Siomai+Rice+Bowl&exact=1")
        self.assertIn(b"Siomai Rice Bowl", response.data)
        self.assertIn(b"exact name match", response.data)

        response = self.client.get("/stalls/1?q=Not+A+Product&exact=1")
        self.assertIn(b"No matching products", response.data)

    def test_cart_add_update_remove_and_undo(self):
        self.login(self.student_email, self.student_password)
        self.add_to_cart(1, 2)

        with self.client.session_transaction() as session:
            self.assertEqual(session["cart"]["items"]["1"], 2)
            self.assertEqual(len(session["cart"]["undo"]), 1)

        self.client.post(
            "/cart/update", data={"product_id": "1", "quantity": "3"}, follow_redirects=True
        )
        with self.client.session_transaction() as session:
            self.assertEqual(session["cart"]["items"]["1"], 3)
            self.assertEqual(len(session["cart"]["undo"]), 2)

        self.client.post("/cart/undo", follow_redirects=True)
        with self.client.session_transaction() as session:
            self.assertEqual(session["cart"]["items"]["1"], 2)
            self.assertEqual(len(session["cart"]["undo"]), 1)

        self.client.post(
            "/cart/update", data={"product_id": "1", "quantity": "0"}, follow_redirects=True
        )
        with self.client.session_transaction() as session:
            self.assertEqual(session["cart"]["items"], {})
            self.assertIsNone(session["cart"]["stall_id"])

    def test_one_stall_per_checkout(self):
        self.login(self.student_email, self.student_password)
        self.add_to_cart(1, 1)
        response = self.add_to_cart(6, 1)

        self.assertIn(b"one stall", response.data.lower())
        with self.client.session_transaction() as session:
            self.assertEqual(list(session["cart"]["items"].keys()), ["1"])

    def test_cart_rejects_quantity_above_stock(self):
        self.login(self.student_email, self.student_password)
        response = self.add_to_cart(3, 999)
        self.assertIn(b"remain in stock", response.data)
        with self.client.session_transaction() as session:
            self.assertNotIn("cart", session)

    # -- checkout / vendor workflow -------------------------------------

    def test_complete_order_workflow(self):
        before = self.db_one("SELECT stock FROM products WHERE id = 1")["stock"]

        self.login(self.student_email, self.student_password)
        self.add_to_cart(1, 2)
        response = self.client.post("/checkout", follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"placed successfully", response.data)

        order = self.db_one("SELECT * FROM orders LIMIT 1")
        self.assertRegex(order["order_number"], r"^CE-\d{8}-\d{4}$")
        self.assertEqual(order["status"], "PENDING")
        self.assertEqual(order["payment_status"], "UNPAID")
        self.assertAlmostEqual(order["total"], 170.00, places=2)
        self.assertEqual(
            self.db_one("SELECT stock FROM products WHERE id = 1")["stock"], before - 2
        )
        self.assertEqual(self.db_one("SELECT COUNT(*) AS c FROM order_items")["c"], 1)

        vendor_id = self.db_one(
            "SELECT id FROM users WHERE email = ?", (self.siomai_email,)
        )["id"]
        student_notifications = self.db_one(
            "SELECT COUNT(*) AS c FROM notifications WHERE user_id = ? AND order_id = ?",
            (order["student_id"], order["id"]),
        )["c"]
        vendor_notifications = self.db_one(
            "SELECT COUNT(*) AS c FROM notifications WHERE user_id = ? AND order_id = ?",
            (vendor_id, order["id"]),
        )["c"]
        self.assertEqual(student_notifications, 1)
        self.assertEqual(vendor_notifications, 1)

        self.logout()
        self.login(self.siomai_email, self.siomai_password)
        response = self.client.get("/vendor/orders")
        self.assertIn(order["order_number"].encode(), response.data)

        # Cannot complete before payment.
        response = self.client.post(
            f"/vendor/orders/{order['id']}/status",
            data={"status": "COMPLETED"},
            follow_redirects=True,
        )
        self.assertIn(b"cannot move", response.data.lower())
        self.assertEqual(
            self.db_one("SELECT status FROM orders WHERE id = ?", (order["id"],))["status"],
            "PENDING",
        )

        self.client.post(
            f"/vendor/orders/{order['id']}/status",
            data={"status": "PREPARING"},
            follow_redirects=True,
        )
        self.client.post(
            f"/vendor/orders/{order['id']}/status",
            data={"status": "READY"},
            follow_redirects=True,
        )

        # Completion must wait until cash payment is recorded.
        response = self.client.post(
            f"/vendor/orders/{order['id']}/status",
            data={"status": "COMPLETED"},
            follow_redirects=True,
        )
        self.assertIn(b"Confirm cash payment", response.data)
        self.assertEqual(
            self.db_one("SELECT status FROM orders WHERE id = ?", (order["id"],))["status"],
            "READY",
        )

        # Payment is only allowed at pickup (READY).
        response = self.client.post(
            f"/vendor/orders/{order['id']}/payment",
            follow_redirects=True,
        )
        self.assertIn(b"Cash payment recorded", response.data)
        self.assertEqual(
            self.db_one("SELECT payment_status FROM orders WHERE id = ?", (order["id"],))[
                "payment_status"
            ],
            "PAID",
        )

        self.client.post(
            f"/vendor/orders/{order['id']}/status",
            data={"status": "COMPLETED"},
            follow_redirects=True,
        )
        completed = self.db_one("SELECT * FROM orders WHERE id = ?", (order["id"],))
        self.assertEqual(completed["status"], "COMPLETED")

        # The vendor dashboard shows money collected for the current period.
        response = self.client.get("/vendor/")
        self.assertIn(b"Money collected", response.data)
        self.assertIn(b"170.00", response.data)

        self.logout()
        self.login(self.student_email, self.student_password)
        response = self.client.get("/notifications")
        self.assertIn(b"ready for pickup", response.data)
        self.assertIn(b"Cash payment", response.data)
        self.assertIn(b"complete", response.data)

    def test_student_cancel_restores_stock(self):
        before = self.db_one("SELECT stock FROM products WHERE id = 1")["stock"]
        order = self.place_test_order(product_id=1, quantity=3)
        self.assertEqual(
            self.db_one("SELECT stock FROM products WHERE id = 1")["stock"], before - 3
        )

        response = self.client.post(
            f"/orders/{order['id']}/cancel", follow_redirects=True
        )
        self.assertIn(b"cancelled", response.data.lower())
        updated = self.db_one("SELECT * FROM orders WHERE id = ?", (order["id"],))
        self.assertEqual(updated["status"], "CANCELLED")
        self.assertEqual(
            self.db_one("SELECT stock FROM products WHERE id = 1")["stock"], before
        )

    def test_checkout_revalidates_stock(self):
        self.login(self.student_email, self.student_password)
        self.add_to_cart(1, 5)
        with self.client.session_transaction() as session:
            cart = session["cart"]

        # Simulate another customer buying most of the stock after the cart was built.
        self.db_execute("UPDATE products SET stock = 2 WHERE id = 1")

        with self.app.app_context():
            with self.assertRaises(OrderError):
                place_order(1, cart)

        self.assertEqual(self.db_one("SELECT COUNT(*) AS c FROM orders")["c"], 0)
        self.assertEqual(self.db_one("SELECT stock FROM products WHERE id = 1")["stock"], 2)

    def test_empty_cart_cannot_checkout(self):
        self.login(self.student_email, self.student_password)
        response = self.client.get("/checkout", follow_redirects=True)
        self.assertIn(b"cart is empty", response.data)
        self.assertEqual(self.db_one("SELECT COUNT(*) AS c FROM orders")["c"], 0)

    def test_order_receipt_and_authorization(self):
        order = self.place_test_order(product_id=1)
        response = self.client.get(f"/orders/{order['id']}/receipt")
        self.assertEqual(response.status_code, 200)
        self.assertIn(order["order_number"].encode(), response.data)

        self.logout()
        self.client.post(
            "/register",
            data={
                "name": "Other Student",
                "email": "other@holycrossianscrave.test",
                "role": "student",
                "password": "Password123!",
                "confirm_password": "Password123!",
            },
            follow_redirects=True,
        )
        response = self.client.get(f"/orders/{order['id']}")
        self.assertEqual(response.status_code, 404)

    # -- sales tracking periods -----------------------------------------

    def test_sales_tracking_accumulates_and_new_record_saves_history(self):
        order = self.place_test_order(product_id=1, quantity=2)
        self.mark_ready_and_paid(order)

        response = self.client.get("/vendor/sales")
        self.assertIn(b"Sales Tracking Periods", response.data)
        self.assertIn(b"Siomai Rice Bowl", response.data)
        self.assertIn(b"170.00", response.data)
        self.assertIn(b"Number of items sold", response.data)
        self.assertIn(b"Total quantity sold", response.data)

        # A second paid order keeps adding to the same open record.
        second = self.place_test_order(product_id=2, quantity=1)
        self.mark_ready_and_paid(second)
        response = self.client.get("/vendor/sales")
        self.assertIn(b"200.00", response.data)

        # Changing the calendar day must not reset the record.
        self.db_execute(
            "UPDATE sales_periods SET started_at = '2020-01-01 08:00:00' WHERE status = 'OPEN'"
        )
        response = self.client.get("/vendor/sales")
        self.assertIn(b"200.00", response.data)
        self.assertEqual(
            self.db_one(
                "SELECT COUNT(*) AS c FROM sales_periods WHERE stall_id = 1 AND status = 'OPEN'"
            )["c"],
            1,
        )

        # New Record closes the current period and starts at zero.
        response = self.client.post("/vendor/sales/new", follow_redirects=True)
        self.assertIn(b"saved to Sales History", response.data)
        self.assertIn(b"0.00", response.data)
        self.assertIn(b"Sales History", response.data)
        closed = self.db_one(
            "SELECT * FROM sales_periods WHERE stall_id = 1 AND status = 'CLOSED' ORDER BY id DESC LIMIT 1"
        )
        self.assertAlmostEqual(closed["total_collected"], 200.00, places=2)
        self.assertEqual(closed["total_items"], 3)
        open_period = self.db_one(
            "SELECT * FROM sales_periods WHERE stall_id = 1 AND status = 'OPEN'"
        )
        self.assertAlmostEqual(open_period["total_collected"], 0.00, places=2)

        # Sales after the new record land only in the new period.
        third = self.place_test_order(product_id=1, quantity=1)
        self.mark_ready_and_paid(third)
        response = self.client.get("/vendor/sales")
        self.assertIn(b"85.00", response.data)
        response = self.client.get("/vendor/")
        self.assertIn(b"85.00", response.data)

        saved_items = self.db_all(
            "SELECT * FROM sales_period_items WHERE period_id = ?", (closed["id"],)
        )
        quantities = {row["product_name"]: row["quantity"] for row in saved_items}
        sale_counts = {row["product_name"]: row["sale_count"] for row in saved_items}
        self.assertEqual(quantities["Siomai Rice Bowl"], 2)
        self.assertEqual(quantities["Pork Siomai (4 pcs)"], 1)
        self.assertEqual(sale_counts["Siomai Rice Bowl"], 1)
        self.assertEqual(sale_counts["Pork Siomai (4 pcs)"], 1)

    # -- admin -----------------------------------------------------------

    def test_admin_applicants_stalls_and_read_only_detail(self):
        self.login(self.admin_email, self.admin_password)

        response = self.client.get("/admin/applicants")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Vendor applicants", response.data)
        self.assertNotIn(b"Stall directory", response.data)
        self.assertNotIn(self.siomai_email.encode(), response.data)

        response = self.client.get("/admin/stalls")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Food stalls", response.data)
        self.assertIn(b"Siomai Stall", response.data)
        self.assertIn(self.siomai_email.encode(), response.data)

        response = self.client.get("/admin/stalls/1")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Siomai Rice Bowl", response.data)
        self.assertIn(self.siomai_email.encode(), response.data)
        self.assertIn(b"read-only", response.data)
        self.assertNotIn(b"Email vendor", response.data)
        self.assertNotIn(b"/admin/stalls/1/edit", response.data)

        # The old admin catalog sections and stall editing are gone.
        self.assertEqual(self.client.get("/admin/categories").status_code, 404)
        self.assertEqual(self.client.get("/admin/products").status_code, 404)
        self.assertEqual(self.client.post("/admin/stalls/1/edit").status_code, 404)

        dashboard = self.client.get("/admin/")
        self.assertNotIn(b"Cash collected", dashboard.data)

    def test_admin_users_filters_and_no_add_user(self):
        self.login(self.admin_email, self.admin_password)

        response = self.client.get("/admin/users")
        self.assertIn(b"All users", response.data)
        self.assertIn(b"Student users", response.data)
        self.assertIn(b"Vendor users", response.data)
        self.assertNotIn(b"Add user", response.data)
        self.assertEqual(self.client.get("/admin/users/new").status_code, 404)

        response = self.client.get("/admin/users?role=student")
        self.assertIn(self.student_email.encode(), response.data)
        self.assertNotIn(self.siomai_email.encode(), response.data)

        response = self.client.get("/admin/users?role=vendor")
        self.assertIn(self.siomai_email.encode(), response.data)
        self.assertNotIn(self.student_email.encode(), response.data)

    def test_admin_can_message_vendor_and_delete_unused_stall(self):
        self.login(self.admin_email, self.admin_password)
        vendor_id = self.db_one(
            "SELECT id FROM users WHERE email = ?", (self.siomai_email,)
        )["id"]

        response = self.client.post(
            "/admin/stalls/1/message",
            data={"message": "Please update your lunch menu."},
            follow_redirects=True,
        )
        self.assertIn(b"Message sent", response.data)
        message = self.db_one("SELECT * FROM messages WHERE vendor_id = ?", (vendor_id,))
        self.assertEqual(message["body"], "Please update your lunch menu.")

        self.logout()
        self.login(self.siomai_email, self.siomai_password)
        response = self.client.get("/vendor/messages")
        self.assertIn(b"Please update your lunch menu.", response.data)

        self.logout()
        self.login(self.admin_email, self.admin_password)
        response = self.client.post("/admin/stalls/5/delete", follow_redirects=True)
        self.assertIn(b"Deleted stall Chicken", response.data)
        self.assertIsNone(self.db_one("SELECT * FROM stalls WHERE id = 5"))
        self.assertEqual(
            self.db_one("SELECT COUNT(*) AS c FROM products WHERE stall_id = 5")["c"], 0
        )

    def test_admin_cannot_delete_stall_with_order_history(self):
        order = self.place_test_order(product_id=1)
        self.logout()
        self.login(self.admin_email, self.admin_password)
        response = self.client.post(
            f"/admin/stalls/{order['stall_id']}/delete", follow_redirects=True
        )
        self.assertIn(b"order history", response.data)
        self.assertIsNotNone(
            self.db_one("SELECT * FROM stalls WHERE id = ?", (order["stall_id"],))
        )

    def test_categories_table_is_gone(self):
        self.assertIsNone(
            self.db_one(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'categories'"
            )
        )
        product_columns = {
            row["name"] for row in self.db_all("PRAGMA table_info(products)")
        }
        self.assertNotIn("category_id", product_columns)

    # -- vendor products -------------------------------------------------

    def test_vendor_manages_own_products(self):
        self.login(self.siomai_email, self.siomai_password)

        response = self.client.post(
            "/vendor/products/new",
            data={
                "name": "Sesame Balls",
                "description": "Sweet sesame-coated rice balls",
                "price": "45.00",
                "stock": "12",
                "is_active": "1",
            },
            follow_redirects=True,
        )
        self.assertIn(b"Added Sesame Balls", response.data)
        product = self.db_one("SELECT * FROM products WHERE name = 'Sesame Balls'")
        self.assertIsNotNone(product)
        self.assertEqual(product["stall_id"], 1)

        response = self.client.post(
            f"/vendor/products/{product['id']}/edit",
            data={
                "name": "Sesame Balls",
                "description": "Updated description",
                "price": "50.00",
                "stock": "8",
                "is_active": "1",
            },
            follow_redirects=True,
        )
        self.assertIn(b"Updated Sesame Balls", response.data)
        edited = self.db_one("SELECT * FROM products WHERE id = ?", (product["id"],))
        self.assertAlmostEqual(edited["price"], 50.00, places=2)
        self.assertEqual(edited["stock"], 8)

        response = self.client.post(
            f"/vendor/products/{product['id']}/delete", follow_redirects=True
        )
        self.assertIn(b"Deleted Sesame Balls", response.data)
        self.assertIsNone(self.db_one("SELECT * FROM products WHERE id = ?", (product["id"],)))

    def test_vendor_rejects_negative_product_values(self):
        self.login(self.siomai_email, self.siomai_password)
        response = self.client.post(
            "/vendor/products/new",
            data={
                "name": "Invalid Product",
                "description": "",
                "price": "-5",
                "stock": "-1",
                "is_active": "1",
            },
            follow_redirects=True,
        )
        self.assertIn(b"Price must be", response.data)
        self.assertIn(b"Stock cannot be negative", response.data)
        self.assertIsNone(self.db_one("SELECT * FROM products WHERE name = 'Invalid Product'"))

    def test_vendor_stock_update_is_scoped_to_own_stall(self):
        self.login(self.sips_email, self.sips_password)
        # Product 1 belongs to Siomai Stall, not Fresh Sips.
        response = self.client.post(
            "/vendor/products/1/stock",
            data={"stock": "999"},
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.db_one("SELECT stock FROM products WHERE id = 1")["stock"], 40)

    # -- photos ----------------------------------------------------------

    def test_vendor_uploads_stall_logo_and_product_photo(self):
        self.login(self.siomai_email, self.siomai_password)

        response = self.client.post(
            "/vendor/stall",
            data={
                "name": "Siomai Stall",
                "description": "Steamed siomai and rice bowls.",
                "is_available": "1",
                "logo": self.image_upload("stall.png"),
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        updated = self.db_one("SELECT image FROM stalls WHERE id = 1")
        self.assertTrue(updated["image"].startswith("uploads/stalls/"))
        self.assertTrue(os.path.isfile(self.stored_path(updated["image"])))

        response = self.client.post(
            "/vendor/products/new",
            data={
                "name": "Photo Special",
                "description": "A dish with a photo",
                "price": "99.00",
                "stock": "4",
                "is_active": "1",
                "photo": self.image_upload("food.png"),
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        created = self.db_one("SELECT image FROM products WHERE name = 'Photo Special'")
        self.assertTrue(created["image"].startswith("uploads/products/"))
        self.assertTrue(os.path.isfile(self.stored_path(created["image"])))

        # Removing the photo clears the database and deletes the file.
        product = self.db_one("SELECT * FROM products WHERE name = 'Photo Special'")
        old_path = product["image"]
        self.client.post(
            f"/vendor/products/{product['id']}/edit",
            data={
                "name": product["name"],
                "description": product["description"],
                "price": str(product["price"]),
                "stock": str(product["stock"]),
                "is_active": "1",
                "remove_photo": "1",
            },
            follow_redirects=True,
        )
        self.assertIsNone(
            self.db_one("SELECT image FROM products WHERE id = ?", (product["id"],))["image"]
        )
        self.assertFalse(os.path.exists(self.stored_path(old_path)))

    def test_vendor_photo_upload_is_scoped_and_rejects_bad_types(self):
        self.login(self.siomai_email, self.siomai_password)

        response = self.client.post(
            "/vendor/products/1/photo",
            data={"photo": self.image_upload("dish.png")},
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            self.db_one("SELECT image FROM products WHERE id = 1")["image"].startswith(
                "uploads/products/"
            )
        )

        # Another stall's product cannot be changed.
        other_product = self.db_one(
            "SELECT p.id FROM products p JOIN stalls s ON s.id = p.stall_id WHERE s.name = 'Fresh Sips' LIMIT 1"
        )
        response = self.client.post(
            f"/vendor/products/{other_product['id']}/photo",
            data={"photo": self.image_upload("other.png")},
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 404)

        # SVG and other non-raster formats are rejected.
        response = self.client.post(
            "/vendor/products/1/photo",
            data={"photo": self.image_upload("bad.svg")},
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        self.assertIn(b"Please choose a PNG", response.data)


if __name__ == "__main__":
    unittest.main()
