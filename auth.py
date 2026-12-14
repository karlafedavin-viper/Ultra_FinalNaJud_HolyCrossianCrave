"""Registration, login, and logout."""

from __future__ import annotations

import re
import sqlite3

from flask import (
    Blueprint,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from db import get_db
from helpers import dashboard_url

bp = Blueprint("auth", __name__)

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@bp.before_app_request
def load_logged_in_user():
    user_id = session.get("user_id")
    if user_id is None:
        g.user = None
    else:
        g.user = get_db().execute(
            """SELECT u.*, s.name AS stall_name, s.image AS stall_image
               FROM users u
               LEFT JOIN stalls s ON s.id = u.stall_id
               WHERE u.id = ?""",
            (user_id,),
        ).fetchone()
        # Session points at a removed account.
        if g.user is None:
            session.clear()


def _safe_next_url(value):
    if value and value.startswith("/") and not value.startswith("//"):
        return value
    return None


@bp.route("/register", methods=("GET", "POST"))
def register():
    if g.user is not None:
        return redirect(dashboard_url())

    form = {
        "name": "",
        "email": "",
        "role": "student",
        "stall_name": "",
        "stall_description": "",
    }

    if request.method == "POST":
        form = {
            "name": request.form.get("name", "").strip(),
            "email": request.form.get("email", "").strip().lower(),
            "role": request.form.get("role", "student"),
            "stall_name": request.form.get("stall_name", "").strip(),
            "stall_description": request.form.get("stall_description", "").strip(),
        }
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        error = None

        if form["role"] not in {"student", "vendor"}:
            error = "Please choose a valid account type."
        elif len(form["name"]) < 2:
            error = "Please enter your full name."
        elif not EMAIL_PATTERN.match(form["email"]):
            error = "Please enter a valid email address."
        elif len(password) < 8:
            error = "Password must be at least 8 characters."
        elif password != confirm:
            error = "Passwords do not match."
        elif form["role"] == "vendor" and len(form["stall_name"]) < 2:
            error = "Please enter the name of your food stall."
        elif form["role"] == "vendor" and not form["stall_description"]:
            error = "Please add a short description of your stall or business."
        elif form["role"] == "vendor" and len(form["stall_description"]) > 200:
            error = "Stall description must be 200 characters or fewer."

        if error is None:
            db = get_db()
            approval_status = "pending" if form["role"] == "vendor" else "approved"
            try:
                cursor = db.execute(
                    """INSERT INTO users
                           (name, email, password_hash, role, approval_status,
                            requested_stall_name, requested_stall_description)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (
                        form["name"],
                        form["email"],
                        generate_password_hash(password),
                        form["role"],
                        approval_status,
                        form["stall_name"] if form["role"] == "vendor" else None,
                        form["stall_description"] if form["role"] == "vendor" else None,
                    ),
                )
                db.commit()
            except sqlite3.IntegrityError:
                error = "An account with that email already exists."
            else:
                session.clear()
                session["user_id"] = cursor.lastrowid
                if form["role"] == "vendor":
                    flash("Your vendor application was submitted for admin review.", "success")
                    return redirect(url_for("vendor.pending"))
                flash(f"Welcome to HolyCrossiansCrave, {form['name'].split()[0]}!", "success")
                return redirect(dashboard_url(form["role"]))

        if error:
            flash(error, "error")

    return render_template("auth/register.html", form=form)


@bp.route("/login", methods=("GET", "POST"))
def login():
    if g.user is not None:
        return redirect(dashboard_url())

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = get_db().execute(
            "SELECT * FROM users WHERE email = ?", (email,)
        ).fetchone()

        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Incorrect email or password.", "error")
        else:
            session.clear()
            session["user_id"] = user["id"]
            flash(f"Welcome back, {user['name'].split()[0]}!", "success")
            destination = _safe_next_url(request.args.get("next"))
            return redirect(destination or dashboard_url(user["role"]))

    return render_template("auth/login.html")


@bp.route("/logout", methods=("POST",))
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("auth.login"))
