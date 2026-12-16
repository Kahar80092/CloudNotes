# CloudNotes

A student PDF library built with Flask. Students can publish revision notes, find material by course and download it for offline study. The same application runs on a laptop with local files or on Amazon EC2 with private S3 storage.

[Run locally](#local-installation) · [AWS deployment](#aws-deployment) · [Tests](#testing) · [Screenshots](#screenshots) · [Architecture notes](docs/architecture.md)

[![CloudNotes dashboard in dark mode with library statistics and recent PDFs](docs/screenshots/dashboard-dark.png)](docs/screenshots/dashboard-dark.png)

## Features

- **Student accounts.** Register, sign in, view a profile and sign out. Passwords are hashed with Werkzeug. Flask-WTF checks CSRF tokens on form submissions.
- **Course library.** Search titles and subjects, filter by branch, semester and subject, and browse paginated results.
- **PDF uploads.** Drop a file or use the file picker. The server checks the extension, PDF header and size, with a maximum of 20 MiB per file.
- **Ownership.** Signed-in students can download shared notes. Only the uploader can edit or delete a note.
- **Storage.** Each row records its storage provider and UUID-based filename. Reusing a display filename creates a separate file. A pending-deletion table supports retries if file removal fails.
- **Interface.** Responsive pages, dark mode, upload progress and a dashboard with download-request counts.

## Technology stack

| Layer | Implementation |
| --- | --- |
| Web UI | Jinja templates, HTML, CSS and vanilla JavaScript |
| Application | Python, Flask application factory, blueprints, Flask-Login, Flask-WTF |
| Persistence | Flask-SQLAlchemy, SQLite, local filesystem or Amazon S3 via Boto3 |
| AWS hosting | Ubuntu on EC2, EBS, IAM instance role, Nginx, Gunicorn and systemd |
| Verification | pytest, GitHub Actions and a separate HTTP smoke test |

## Cloud architecture

```mermaid
flowchart LR
    Browser["Student browser"] -->|"localhost 8081"| Tunnel["SSH tunnel"]
    subgraph Host["Amazon EC2"]
        Proxy["Nginx • 127.0.0.1:8080"] --> WSGI["Gunicorn • 127.0.0.1:8000"]
        WSGI --> App["Flask"]
        App --> DB[("SQLite on EBS")]
        App --> Storage["Storage service"]
        Storage -->|"local rows"| Disk["EC2 uploads directory"]
    end
    Tunnel --> Proxy
    IAM["EC2 IAM role"] -.->|"temporary credentials"| Storage
    Storage -->|"upload or delete"| Bucket[("Private S3 bucket")]
    App -.->|"signed redirect after login check"| Browser
    Browser -->|"HTTPS GET with signed URL"| Bucket
```

The browser sends uploads to Flask. After validation, the storage service writes the PDF and Flask commits the metadata. For an S3 download, Flask checks the session and issues a redirect valid for up to five minutes. The browser retrieves the PDF from S3 directly. Anyone holding the signed link can use it while valid, so keep it out of logs and screenshots.

The current deployment uses a private tunnel. The loopback addresses work on the machine running the corresponding service or tunnel. There is no public demo URL.

## Local installation

Use Python 3.11 or 3.12. From the repository root in Windows PowerShell, run these steps for a fresh checkout.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) {
    .\.venv\Scripts\python.exe -c "from pathlib import Path; import secrets; Path('.env').open('x', encoding='utf-8').write(Path('.env.example').read_text(encoding='utf-8').replace('replace-with-a-secure-random-key', secrets.token_hex(32)))"
}
.\.venv\Scripts\python.exe -m flask --app app run --host 127.0.0.1 --port 5000
```

On Linux or macOS, use `python3 -m venv .venv` and substitute `.venv/bin/python` for the Windows interpreter. With no `.env`, local mode uses an ephemeral session secret. Set a private, random `SECRET_KEY` for sessions that survive restarts.

Open [the local library](http://127.0.0.1:5000/), register, sign in and upload a sample PDF. Flask creates the database on first run. The default setup needs no AWS account, credentials or tunnel. Install dependencies before working offline.

| Setting | Local | EC2 with S3 |
| --- | --- | --- |
| `STORAGE_PROVIDER` | `local` | `s3` |
| `DATABASE_URL` | Defaults to `instance/cloudnotes.db` | `sqlite:////var/lib/cloudnotes/cloudnotes.db` |
| `UPLOAD_DIRECTORY` | Defaults to `uploads/` | `/var/lib/cloudnotes/uploads` for local rows |
| `AWS_REGION` / `AWS_S3_BUCKET` | Unused | Bucket region and private bucket name |
| `AWS_PROFILE` | Unset | Unset for the EC2 role |
| `MAX_UPLOAD_MB` | 1–20, default 20 | Same |
| `SESSION_COOKIE_SECURE` | `0` on loopback HTTP | `0` for HTTP over SSH, `1` for HTTPS |

See [safe example settings](.env.example) and the [offline demonstration guide](docs/local-setup.md). Changing the default provider only affects future uploads. The two installations have separate libraries.

## AWS deployment

1. Start with an authorized Ubuntu EC2 host. Verify its SSH host fingerprint independently and restrict SSH access. Back up existing data before an update. Keep the PEM outside this repository.
2. Build the source archive with `python deploy/package.py`. Inspect the file list, transfer it with SCP and run the included installer on the host. Follow the [exact deployment commands](docs/aws-deployment.md). The installer updates Ubuntu packages and manages Nginx and systemd, so review it before running on a shared host.
3. The installer starts with local storage for a new installation. Configure S3 as below. Verify `systemctl is-active cloudnotes nginx` and check the login page on EC2 at `http://127.0.0.1:8080/login`.
4. Forward local port 8081 to EC2 loopback port 8080 using the [SSH tunnel instructions](docs/aws-deployment.md#verify-and-access-privately). Open [CloudNotes through the tunnel](http://127.0.0.1:8081/).

### S3 and IAM integration

Keep Block Public Access enabled and use SSE-S3. Attach an instance role with `s3:PutObject`, `s3:GetObject` and `s3:DeleteObject` scoped to `arn:aws:s3:::YOUR-BUCKET/notes/*`. See the [example IAM policy](docs/aws-setup.md) and [EC2 checklist](docs/aws-s3-setup.md). No static AWS keys are needed.

Edit the following settings in `/etc/cloudnotes/cloudnotes.env` on EC2, preserving the other entries. Replace the sample bucket and region with your own.

```dotenv
STORAGE_PROVIDER=s3
AWS_REGION=ap-south-1
AWS_S3_BUCKET=your-private-bucket
```

Restart the application with `sudo systemctl restart cloudnotes`. Use a disposable PDF to check the `notes/` object, compare the downloaded bytes, verify anonymous access is denied and confirm owner deletion removes the current object. SQLite holds user data and note metadata, so a bucket backup alone cannot restore the library.

## Testing

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
```

Tests use isolated databases and temporary uploads. Coverage includes authentication, CSRF, ownership, validation, file collisions, local operation without AWS, mixed providers, regional URL signing, failed S3 writes and deletion retries. S3 operations use mocks and offline signing. [GitHub Actions](.github/workflows/tests.yml) runs on pushes and pull requests.

For an optional HTTP test, run `python deploy/smoke.py http://127.0.0.1:5000` against a disposable server. It registers two accounts and leaves them in that database. Use the [live S3 checks](docs/aws-s3-setup.md#verify-a-complete-transfer) separately.

## Screenshots

These screenshots show the live AWS deployment in Chrome through the SSH tunnel. Student names are masked for privacy. The [dark dashboard](docs/screenshots/dashboard-dark.png) appears at the top of this page. Select any image to view it at full size.

| Sign in | Registration |
| --- | --- |
| [![Sign-in form with empty email and password fields](docs/screenshots/login.png)](docs/screenshots/login.png) | [![Registration form with branch and semester fields](docs/screenshots/register.png)](docs/screenshots/register.png) |
| **Dashboard in light mode** | **Browse notes** |
| [![Light dashboard showing library totals and recent notes](docs/screenshots/dashboard-light.png)](docs/screenshots/dashboard-light.png) | [![Course library with search, subject, branch and semester filters](docs/screenshots/notes.png)](docs/screenshots/notes.png) |
| **Upload notes** | **My uploads** |
| [![Upload form with course details and a PDF drop zone](docs/screenshots/upload.png)](docs/screenshots/upload.png) | [![My uploads with download, edit and delete controls](docs/screenshots/my-uploads.png)](docs/screenshots/my-uploads.png) |

## Limitations and future enhancements

- File-header checks cannot establish PDF safety. Add malware scanning, quarantine and moderation before accepting public submissions.
- Add email verification, password recovery and rate limits before opening registration broadly.
- For concurrent writers across multiple hosts, introduce schema migrations and a shared database such as PostgreSQL.
- Move cleanup retries to a monitored worker and reconcile orphaned objects after interrupted uploads.

## License

[MIT](LICENSE)
