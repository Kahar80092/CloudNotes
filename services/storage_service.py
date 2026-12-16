import re
import shutil
from pathlib import Path

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from flask import current_app, redirect, send_file
from werkzeug.http import dump_options_header


class StorageError(Exception):
    pass


def local_path(key):
    if not re.fullmatch(r"[0-9a-f]{32}\.pdf", key):
        raise StorageError("Invalid object key.")
    directory = Path(current_app.config["UPLOAD_DIRECTORY"]).resolve()
    path = directory / key
    if path.is_symlink():
        raise StorageError("Unexpected symbolic link in upload directory.")
    return path


def s3_settings():
    config = current_app.config
    if not config["AWS_S3_BUCKET"]:
        raise StorageError("AWS_S3_BUCKET is required for S3 storage.")
    session = boto3.Session(profile_name=config["AWS_PROFILE"], region_name=config["AWS_REGION"])
    # Sign the regional host directly. A redirect changes the signed Host header.
    options = Config(signature_version="s3v4", s3={"addressing_style": "virtual"})
    return session.client("s3", config=options), config["AWS_S3_BUCKET"]


def save_file(provider, key, stream):
    try:
        if provider == "local":
            path = local_path(key)
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as destination:
                try:
                    shutil.copyfileobj(stream, destination)
                except OSError:
                    destination.close()
                    path.unlink(missing_ok=True)
                    raise
        else:
            client, bucket = s3_settings()
            # Validated PDFs fit in one request. Never replace an existing key.
            client.put_object(
                Bucket=bucket, Key=f"notes/{key}", Body=stream,
                ContentType="application/pdf", IfNoneMatch="*", ServerSideEncryption="AES256",
            )
    except (OSError, BotoCoreError, ClientError) as exc:
        raise StorageError("The file could not be stored.") from exc


def download_file(note):
    try:
        if note.storage_provider == "local":
            return send_file(local_path(note.storage_key), mimetype="application/pdf",
                             as_attachment=True, download_name=note.original_filename, conditional=False)
        client, bucket = s3_settings()
        url = client.generate_presigned_url("get_object", Params={
            "Bucket": bucket, "Key": f"notes/{note.storage_key}",
            "ResponseContentDisposition": dump_options_header("attachment", {"filename": note.original_filename}),
        }, ExpiresIn=300)
        return redirect(url)
    except (OSError, BotoCoreError, ClientError) as exc:
        raise StorageError("The file could not be downloaded.") from exc


def delete_file(provider, key):
    try:
        if provider == "local":
            local_path(key).unlink(missing_ok=True)
        else:
            client, bucket = s3_settings()
            client.delete_object(Bucket=bucket, Key=f"notes/{key}")
    except (OSError, BotoCoreError, ClientError) as exc:
        raise StorageError("The stored file could not be removed.") from exc
