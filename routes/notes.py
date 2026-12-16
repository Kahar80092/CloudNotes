from uuid import uuid4

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import or_
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import joinedload
from werkzeug.utils import secure_filename

from extensions import db
from models import Note, PendingDeletion
from services.maintenance import purge
from services.storage_service import StorageError, download_file, save_file

bp = Blueprint("notes", __name__)


def metadata():
    fields = {key: request.form.get(key, "").strip() for key in ("title", "description", "subject", "branch")}
    fields["semester"] = request.form.get("semester", type=int)
    if not all(1 <= len(fields[key]) <= limit for key, limit in
               (("title", 140), ("description", 2000), ("subject", 100), ("branch", 80))):
        raise ValueError("Fill in all note details within the indicated limits.")
    if fields["semester"] not in range(1, 9):
        raise ValueError("Select a semester from 1 to 8.")
    return fields


def owner_note(note_id):
    note = db.get_or_404(Note, note_id)
    if note.uploaded_by != current_user.id:
        abort(403)
    return note


@bp.get("/notes")
@login_required
def browse():
    filters = {key: request.args.get(key, "").strip() for key in ("q", "subject", "branch", "semester")}
    query = db.select(Note).options(joinedload(Note.uploader))
    if filters["q"]:
        query = query.where(or_(Note.title.icontains(filters["q"], autoescape=True),
                                Note.subject.icontains(filters["q"], autoescape=True)))
    for key in ("subject", "branch"):
        if filters[key]:
            query = query.filter_by(**{key: filters[key]})
    if filters["semester"]:
        query = query.filter_by(semester=request.args.get("semester", type=int))
    choices = {field: db.session.scalars(db.select(column).distinct().order_by(column)).all()
               for field, column in (("subject", Note.subject), ("branch", Note.branch))}
    page = db.paginate(query.order_by(Note.upload_date.desc(), Note.id.desc()), per_page=12)
    return render_template("browse.html", notes=page.items, page=page, filters=filters, choices=choices)


@bp.get("/my-uploads")
@login_required
def my_uploads():
    query = db.select(Note).filter_by(uploaded_by=current_user.id).options(joinedload(Note.uploader))
    notes = db.session.scalars(query.order_by(Note.upload_date.desc(), Note.id.desc())).all()
    return render_template("my_uploads.html", notes=notes)


@bp.route("/upload", methods=["GET", "POST"])
@login_required
def upload():
    if request.method == "POST":
        try:
            fields = metadata()
            file = request.files.get("pdf")
            filename = secure_filename(file.filename or "") if file else ""
            if not filename.lower().endswith(".pdf") or len(filename) > 180:
                raise ValueError("Choose a PDF with a file name up to 180 characters.")
            if file.stream.read(5) != b"%PDF-":
                raise ValueError("The file does not have a valid PDF signature.")
            size = file.stream.seek(0, 2)
            if size > current_app.config["MAX_FILE_BYTES"]:
                raise ValueError("The PDF exceeds the upload limit.")
            file.stream.seek(0)
        except ValueError as error:
            flash(str(error), "error")
            return render_template("upload.html"), 422

        provider = current_app.config["STORAGE_PROVIDER"]
        key = f"{uuid4().hex}.pdf"
        try:
            save_file(provider, key, file.stream)
        except StorageError:
            current_app.logger.warning("Upload storage failed", exc_info=True)
            flash("Storage is unavailable. Please retry the upload.", "error")
            return render_template("upload.html"), 503

        note = Note(**fields, original_filename=filename, storage_key=key,
                    storage_provider=provider, file_size=size, uploaded_by=current_user.id)
        db.session.add(note)
        try:
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            db.session.add(PendingDeletion(storage_key=key, storage_provider=provider))
            try:
                db.session.commit()
                purge(db.session.get(PendingDeletion, key))
            except SQLAlchemyError:
                db.session.rollback()
                current_app.logger.exception("Manual cleanup may be needed for %s", key)
            raise
        flash("Your note is now in the library.", "success")
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return {"location": url_for("notes.my_uploads")}, 201
        return redirect(url_for("notes.my_uploads"), code=303)
    return render_template("upload.html")


@bp.route("/notes/<int:note_id>/edit", methods=["GET", "POST"])
@login_required
def edit(note_id):
    note = owner_note(note_id)
    if request.method == "POST":
        try:
            fields = metadata()
        except ValueError as error:
            flash(str(error), "error")
            return render_template("edit_note.html", note=note), 422
        for key, value in fields.items():
            setattr(note, key, value)
        db.session.commit()
        flash("Note details updated.", "success")
        return redirect(url_for("notes.my_uploads"), code=303)
    return render_template("edit_note.html", note=note)


@bp.post("/notes/<int:note_id>/delete")
@login_required
def delete(note_id):
    note = owner_note(note_id)
    record = PendingDeletion(storage_key=note.storage_key, storage_provider=note.storage_provider)
    # A concurrent deletion that already removed this row must not enqueue it again.
    removed = db.session.execute(db.delete(Note).where(Note.id == note.id, Note.uploaded_by == current_user.id))
    if removed.rowcount:
        db.session.add(record)
        db.session.commit()
        if not purge(record):
            flash("Note removed. Stored file cleanup is pending.", "error")
            return redirect(url_for("notes.my_uploads"), code=303)
    flash("Note deleted.", "success")
    return redirect(url_for("notes.my_uploads"), code=303)


@bp.get("/notes/<int:note_id>/download")
@login_required
def download(note_id):
    note = db.get_or_404(Note, note_id)
    try:
        response = download_file(note)
    except StorageError:
        current_app.logger.warning("Download storage failed", exc_info=True)
        flash("This file is temporarily unavailable.", "error")
        return redirect(url_for("notes.browse"))
    if request.method == "GET":
        db.session.execute(db.update(Note).where(Note.id == note_id)
                           .values(download_count=Note.download_count + 1))
        db.session.commit()
    response.headers["Cache-Control"] = "private, no-store"
    return response
