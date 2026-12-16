import click
from flask import current_app
from sqlalchemy.exc import SQLAlchemyError

from extensions import db
from models import Note, PendingDeletion
from services.storage_service import StorageError, delete_file, local_path, save_file


def purge(record):
    try:
        delete_file(record.storage_provider, record.storage_key)
        db.session.delete(record)
        db.session.commit()
    except (StorageError, SQLAlchemyError):
        db.session.rollback()
        current_app.logger.warning("Object cleanup pending for %s", record.storage_key)
        return False
    return True


def register_commands(app):
    @app.cli.command("purge-deleted-files")
    def purge_deleted_files():
        """Retry pending file deletions."""
        pending = db.session.scalars(db.select(PendingDeletion)).all()
        deleted = sum(purge(record) for record in pending)
        click.echo(f"Removed {deleted} of {len(pending)} pending files.")
        if deleted != len(pending):
            raise click.ClickException("Some files still require cleanup.")

    @app.cli.command("migrate-local-to-s3")
    def migrate_local_to_s3():
        """Copy local files to S3. Run with the website stopped."""
        notes = db.session.scalars(db.select(Note).filter_by(storage_provider="local")).all()
        for note in notes:
            try:
                with local_path(note.storage_key).open("rb") as source:
                    save_file("s3", note.storage_key, source)
                note.storage_provider = "s3"
                db.session.commit()
            except (OSError, StorageError, SQLAlchemyError) as exc:
                db.session.rollback()
                raise click.ClickException(f"Migration stopped at note {note.id}. Fix the storage or database issue and rerun.") from exc
        click.echo(f"Migrated {len(notes)} notes. Original local copies were retained.")
