import re

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from extensions import db
from models import User

bp = Blueprint("auth", __name__)


@bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    if request.method == "POST":
        name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        branch = request.form.get("branch", "").strip()
        semester = request.form.get("semester", type=int)
        password = request.form.get("password", "")
        if not (
            1 <= len(name) <= 100 and 1 <= len(branch) <= 80
            and semester in range(1, 9) and len(email) <= 254
            and re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email)
            and 8 <= len(password) <= 128
        ):
            flash("Check your details and use a password of 8–128 characters.", "error")
        else:
            user = User(full_name=name, email=email, branch=branch, semester=semester,
                        password_hash=generate_password_hash(password))
            db.session.add(user)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash("An account already uses that email.", "error")
            else:
                flash("Account created. Sign in to continue.", "success")
                return redirect(url_for("auth.login"))
    return render_template("register.html")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = db.session.scalar(db.select(User).filter_by(email=email)) if len(email) <= 254 else None
        if user and len(password) <= 128 and check_password_hash(user.password_hash, password):
            login_user(user)
            flash("Welcome back!", "success")
            return redirect(url_for("main.dashboard"))
        flash("The email or password is incorrect.", "error")
    return render_template("login.html")


@bp.post("/logout")
@login_required
def logout():
    logout_user()
    flash("You signed out.", "success")
    return redirect(url_for("main.home"))
