from unittest.mock import Mock

from botocore.exceptions import ClientError

from conftest import token
from extensions import db
from models import Note, PendingDeletion
from services.storage_service import local_path, StorageError
from test_notes import PDF, upload

import pytest


def test_switch_storage_and_sign_download(app, student, monkeypatch):
    assert upload(student, filename="../../lecture.pdf").status_code == 303
    client = Mock()
    client.generate_presigned_url.return_value = "https://example.test/signed"
    monkeypatch.setattr("services.storage_service.s3_settings", lambda: (client, "test-bucket"))
    app.config["STORAGE_PROVIDER"] = "s3"
    assert upload(student, filename="lecture.pdf").status_code == 303
    with app.app_context():
        local, remote = db.session.scalars(db.select(Note).order_by(Note.id)).all()
        assert local.storage_provider == "local"
        assert local.original_filename == "lecture.pdf"
        assert remote.storage_provider == "s3"
        assert remote.storage_key != local.storage_key
        key = f"notes/{remote.storage_key}"
        with pytest.raises(StorageError):
            local_path("../lecture.pdf")
    params = client.put_object.call_args.kwargs
    assert (params["Bucket"], params["Key"]) == ("test-bucket", key)
    assert params["IfNoneMatch"] == "*"
    assert params["ServerSideEncryption"] == "AES256"
    response = student.get("/notes/1/download")
    assert response.data == PDF
    response.close()
    assert student.get("/notes/2/download").location == "https://example.test/signed"
    assert client.generate_presigned_url.call_args.kwargs["ExpiresIn"] == 300
    assert student.post("/notes/2/delete", data={"csrf_token": token(student, "/my-uploads")}).status_code == 303
    client.delete_object.assert_called_once_with(Bucket="test-bucket", Key=key)


def test_migration_and_retry_pending_deletion(app, student, monkeypatch):
    assert upload(student).status_code == 303
    client = Mock()
    monkeypatch.setattr("services.storage_service.s3_settings", lambda: (client, "test-bucket"))
    ran = app.test_cli_runner().invoke(args=["migrate-local-to-s3"])
    assert ran.exit_code == 0, ran.output
    with app.app_context():
        note = db.session.get(Note, 1)
        assert note.storage_provider == "s3"
        assert local_path(note.storage_key).exists()

    client.delete_object.side_effect = ClientError({"Error": {"Code": "AccessDenied"}}, "DeleteObject")
    assert student.post("/notes/1/delete", data={"csrf_token": token(student, "/my-uploads")}).status_code == 303
    with app.app_context():
        assert db.session.scalar(db.select(PendingDeletion)) is not None
        assert db.session.get(Note, 1) is None
    client.delete_object.side_effect = None
    ran = app.test_cli_runner().invoke(args=["purge-deleted-files"])
    assert ran.exit_code == 0, ran.output
    with app.app_context():
        assert db.session.scalar(db.select(PendingDeletion)) is None


def test_s3_upload_failure_preserves_database(app, student, monkeypatch):
    app.config["STORAGE_PROVIDER"] = "s3"
    client = Mock()
    client.put_object.side_effect = ClientError({"Error": {"Code": "AccessDenied"}}, "PutObject")
    monkeypatch.setattr("services.storage_service.s3_settings", lambda: (client, "test-bucket"))
    assert upload(student).status_code == 503
    with app.app_context():
        assert db.session.scalar(db.select(Note)) is None


def test_mumbai_download_signs_regional_host(app, monkeypatch):
    from urllib.parse import urlsplit
    from services.storage_service import s3_settings

    monkeypatch.delenv("AWS_PROFILE", raising=False)
    monkeypatch.delenv("AWS_DEFAULT_PROFILE", raising=False)
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "offline-test")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "offline-test")
    app.config.update(AWS_PROFILE=None, AWS_REGION="ap-south-1")
    with app.app_context():
        client, bucket = s3_settings()
        host = urlsplit(client.generate_presigned_url(
            "get_object", Params={"Bucket": bucket, "Key": "notes/test.pdf"}, ExpiresIn=300
        )).hostname
    assert host == "test-bucket.s3.ap-south-1.amazonaws.com"


def test_local_storage_without_aws(app, student, monkeypatch):
    for name in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN", "AWS_PROFILE"):
        monkeypatch.delenv(name, raising=False)
    app.config.update(AWS_S3_BUCKET=None, AWS_PROFILE=None)
    session = Mock(side_effect=AssertionError("Local operations must not start an AWS session"))
    monkeypatch.setattr("services.storage_service.boto3.Session", session)

    for content in (PDF, PDF + b"\n"):
        assert upload(student, content=content, filename="same.pdf").status_code == 303
    with app.app_context():
        notes = db.session.scalars(db.select(Note).order_by(Note.id)).all()
        assert len({note.storage_key for note in notes}) == 2
        assert all(note.storage_provider == "local" for note in notes)
    with student.get("/notes/1/download") as response:
        assert response.data == PDF
    csrf = token(student, "/my-uploads")
    assert student.post("/notes/1/delete", data={"csrf_token": csrf}).status_code == 303
    with student.get("/notes/2/download") as response:
        assert response.data == PDF + b"\n"
    session.assert_not_called()


def test_s3_refuses_collision_without_deleting_existing_object(app, student, monkeypatch):
    app.config["STORAGE_PROVIDER"] = "s3"
    client = Mock()
    client.put_object.side_effect = ClientError({"Error": {"Code": "PreconditionFailed"}}, "PutObject")
    monkeypatch.setattr("services.storage_service.s3_settings", lambda: (client, "test-bucket"))
    assert upload(student).status_code == 503
    client.delete_object.assert_not_called()
    with app.app_context():
        assert db.session.scalar(db.select(Note)) is None
        assert db.session.scalar(db.select(PendingDeletion)) is None
