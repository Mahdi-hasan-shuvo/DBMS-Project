"""Single-admin authentication for PharmaCare DBMS."""
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from db import get_db

bp = Blueprint("auth", __name__)


def create_admin_table():
    """Create/migrate the separate admin table without altering pharmacy data."""
    db = get_db()
    if db.is_mysql:
        db.execute("""
            CREATE TABLE IF NOT EXISTS app_admin (
                admin_id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(100) NOT NULL UNIQUE,
                email VARCHAR(255) NULL,
                mobile VARCHAR(30) NULL,
                nationality VARCHAR(100) NULL,
                password_hash VARCHAR(255) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        columns = {row["COLUMN_NAME"] for row in db.query(
            "SELECT COLUMN_NAME FROM information_schema.columns "
            "WHERE table_schema = DATABASE() AND table_name = 'app_admin'"
        )}
        for name, definition in (
            ("email", "VARCHAR(255) NULL"),
            ("mobile", "VARCHAR(30) NULL"),
            ("nationality", "VARCHAR(100) NULL"),
        ):
            if name not in columns:
                db.execute(f"ALTER TABLE app_admin ADD COLUMN {name} {definition}")
    else:
        db.execute("""
            CREATE TABLE IF NOT EXISTS app_admin (
                admin_id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                email TEXT,
                mobile TEXT,
                nationality TEXT,
                password_hash TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        columns = {row["name"] for row in db.query("PRAGMA table_info(app_admin)")}
        for name in ("email", "mobile", "nationality"):
            if name not in columns:
                db.execute(f"ALTER TABLE app_admin ADD COLUMN {name} TEXT")


def admin_exists():
    return bool(get_db().scalar("SELECT COUNT(*) FROM app_admin", default=0))


def logged_in_admin():
    """The admin row for the current session, or None."""
    if "admin_id" not in session:
        return None
    return get_db().one("SELECT admin_id FROM app_admin WHERE admin_id = ?", (session["admin_id"],))


@bp.route("/register", methods=["GET", "POST"])
def register():
    # The first account can be created by anyone (first run). After that, only a
    # logged-in admin can add more accounts.
    first_account = not admin_exists()
    if not first_account and not logged_in_admin():
        flash("An admin account already exists. Please log in to add more accounts.", "warning")
        return redirect(url_for("auth.login"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        mobile = request.form.get("mobile", "").strip()
        nationality = request.form.get("nationality", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        if not all((username, email, mobile, nationality, password, confirm)):
            flash("Please complete all fields.", "danger")
        elif "@" not in email or "." not in email.rsplit("@", 1)[-1]:
            flash("Please enter a valid email address.", "danger")
        elif len("".join(ch for ch in mobile if ch.isdigit())) < 7:
            flash("Please enter a valid mobile number.", "danger")
        elif len(password) < 8:
            flash("New password must be at least 8 characters.", "danger")
        elif password != confirm:
            flash("Passwords do not match.", "danger")
        elif get_db().one("SELECT admin_id FROM app_admin WHERE username = ?", (username,)):
            flash("That username is already taken. Choose another one.", "danger")
        else:
            try:
                get_db().execute(
                    "INSERT INTO app_admin (username, email, mobile, nationality, password_hash) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (username, email, mobile, nationality, generate_password_hash(password)),
                )
            except Exception:
                flash("Could not create the account. Check your details and try again.", "danger")
            else:
                if first_account:
                    flash("Admin account created. Please log in.", "success")
                    return redirect(url_for("auth.login"))
                flash(f"Account '{username}' created. They can now log in.", "success")
                return redirect(url_for("auth.register"))

    accounts = [] if first_account else get_db().query(
        "SELECT username, email, created_at FROM app_admin ORDER BY admin_id")
    return render_template("auth/register.html", first_account=first_account, accounts=accounts)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if not admin_exists():
        return redirect(url_for("auth.register"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        admin = get_db().one(
            "SELECT admin_id, username, password_hash FROM app_admin WHERE username = ?",
            (username,),
        )
        if admin and check_password_hash(admin["password_hash"], password):
            session.clear()
            session["admin_id"] = admin["admin_id"]
            session["admin_username"] = admin["username"]
            flash("Login successful. Welcome to PharmaCare!", "success")
            return redirect(url_for("dashboard.index"))
        flash("Incorrect username or password.", "danger")

    return render_template("auth/login.html")


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("auth.login"))
