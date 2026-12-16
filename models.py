from datetime import datetime, timezone

from flask_login import UserMixin

from extensions import db


def utc_now():
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(254), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    branch = db.Column(db.String(80), nullable=False)
    semester = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)
    notes = db.relationship("Note", back_populates="uploader")


class Note(db.Model):
    __tablename__ = "notes"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(140), nullable=False)
    description = db.Column(db.String(2000), nullable=False)
    subject = db.Column(db.String(100), nullable=False, index=True)
    branch = db.Column(db.String(80), nullable=False, index=True)
    semester = db.Column(db.Integer, nullable=False, index=True)
    original_filename = db.Column(db.String(180), nullable=False)
    storage_key = db.Column(db.String(64), unique=True, nullable=False)
    storage_provider = db.Column(db.String(10), nullable=False)
    file_size = db.Column(db.Integer, nullable=False)
    uploaded_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    upload_date = db.Column(db.DateTime, default=utc_now, nullable=False)
    download_count = db.Column(db.Integer, default=0, nullable=False)
    uploader = db.relationship("User", back_populates="notes")


class PendingDeletion(db.Model):
    """Durable cleanup records for objects whose notes have been deleted."""

    storage_key = db.Column(db.String(64), primary_key=True)
    storage_provider = db.Column(db.String(10), nullable=False)
