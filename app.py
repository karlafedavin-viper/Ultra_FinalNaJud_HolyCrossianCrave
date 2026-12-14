"""HolyCrossiansCrave application entry point.

Run locally with:
    python -m flask --app app run --debug --port 5055
or:
    python app.py
"""

import os
from pathlib import Path

from flask import Flask, g, render_template

from helpers import (
    cart_item_count,
    pending_applicant_count,
    pretty_datetime,
    peso,
    stall_icon,
    status_badge_class,
    status_label,
    unread_notification_count,
    vendor_unread_messages,
)

BASE_DIR = Path(__file__).resolve().parent
DEV_SECRET = "campus-eats-dev-secret-change-me"


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY") or DEV_SECRET,
        DATABASE=os.environ.get(
            "HOLYCROSSIANSCRAVE_DATABASE", str(Path(app.instance_path) / "holycrossianscrave.sqlite")
        ),
        LOW_STOCK_THRESHOLD=5,
        AUTO_INIT=True,
        UPLOAD_FOLDER=os.environ.get(
            "HOLYCROSSIANSCRAVE_UPLOADS", str(Path(app.static_folder) / "uploads")
        ),
        MAX_CONTENT_LENGTH=5 * 1024 * 1024,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("SESSION_COOKIE_SECURE", "false").lower()
        in {"1", "true", "yes"},
    )

    if test_config is not None:
        app.config.update(test_config)

    if (
        os.environ.get("FLASK_ENV") == "production"
        and app.config["SECRET_KEY"] == DEV_SECRET
        and not app.config.get("TESTING")
    ):
        raise RuntimeError("Set a strong SECRET_KEY before running in production.")

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
    upload_folder = Path(app.config["UPLOAD_FOLDER"])
    (upload_folder / "stalls").mkdir(parents=True, exist_ok=True)
    (upload_folder / "products").mkdir(parents=True, exist_ok=True)

    if os.environ.get("RENDER"):
        from werkzeug.middleware.proxy_fix import ProxyFix

        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    from db import database_is_initialized, init_app as init_db_app, init_db, seed_database

    init_db_app(app)

    from auth import bp as auth_bp
    from student import bp as student_bp
    from vendor import bp as vendor_bp
    from admin import bp as admin_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(vendor_bp)
    app.register_blueprint(admin_bp)

    with app.app_context():
        if app.config.get("AUTO_INIT") and not database_is_initialized():
            init_db()
            seed_database()
            app.logger.info("Initialised HolyCrossiansCrave database with demo data.")

    @app.context_processor
    def inject_layout_data():
        user = g.get("user")
        return {
            "unread_count": unread_notification_count() if user else 0,
            "cart_count": cart_item_count(),
            "vendor_unread_messages": (
                vendor_unread_messages()
                if user and user["role"] == "vendor" and user["approval_status"] == "approved"
                else 0
            ),
            "pending_applicant_count": (
                pending_applicant_count() if user and user["role"] == "admin" else 0
            ),
            "app_year": 2026,
        }

    app.jinja_env.filters["peso"] = peso
    app.jinja_env.filters["pretty_datetime"] = pretty_datetime
    app.jinja_env.filters["stall_icon"] = stall_icon
    app.jinja_env.filters["status_label"] = status_label
    app.jinja_env.filters["status_badge_class"] = status_badge_class

    @app.errorhandler(403)
    def forbidden(_error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def server_error(_error):
        return render_template("errors/500.html"), 500

    return app


app = create_app()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5055))
    debug = os.environ.get("FLASK_ENV") != "production"
    app.run(host="0.0.0.0", debug=debug, port=port)
