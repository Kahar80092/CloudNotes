from flask import Blueprint, render_template
from flask_login import current_user, login_required
from sqlalchemy import func
from sqlalchemy.orm import joinedload

from extensions import db
from models import Note, User

bp = Blueprint("main", __name__)


@bp.get("/")
def home():
    return render_template("index.html")


@bp.get("/about")
def about():
    return render_template("about.html")


@bp.get("/dashboard")
@login_required
def dashboard():
    stats = {
        "Total notes": db.session.scalar(db.select(func.count(Note.id))),
        "Students": db.session.scalar(db.select(func.count(User.id))),
        "My uploads": db.session.scalar(db.select(func.count(Note.id)).where(Note.uploaded_by == current_user.id)),
        "Download requests": db.session.scalar(db.select(func.sum(Note.download_count))) or 0,
    }
    notes = db.session.scalars(db.select(Note).options(joinedload(Note.uploader))
                               .order_by(Note.upload_date.desc(), Note.id.desc()).limit(6)).all()
    return render_template("dashboard.html", stats=stats, notes=notes)


@bp.get("/profile")
@login_required
def profile():
    return render_template("profile.html")
