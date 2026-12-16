# Windows setup and offline demonstration

## Before the interview

Install dependencies while online using the [local installation guide](../README.md#local-installation). Use the project's Python interpreter. Keep `STORAGE_PROVIDER=local` in `.env` and `SESSION_COOKIE_SECURE=0` for loopback HTTP. Leave AWS profile and credential variables out of the demo configuration. Keep the virtual environment on this laptop.

The default local database is `instance/cloudnotes.db` and PDFs are in `uploads/`. Stop the app and back up both together outside Git. EC2 and S3 have independent data. If cloud access may expire, export authorized backups of the EC2 database, local PDFs and S3 objects in advance. Retain the key-to-file mapping. A database containing S3 rows still needs the corresponding objects and access to S3. Switching the provider does not download those objects.

## Isolated placement demo after Free Tier expiration

Run the following in a **new PowerShell terminal** from the repository root. This uses a separate demo database and upload directory under the ignored `instance/` folder. It leaves the usual local library intact and works when EC2 is off. The same demo accounts and notes are available on the next run.

```powershell
$env:STORAGE_PROVIDER = 'local'
$env:DATABASE_URL = 'sqlite:///placement-demo.db'
$env:UPLOAD_DIRECTORY = Join-Path (Get-Location) 'instance\placement-uploads'
$env:SESSION_COOKIE_SECURE = '0'
$env:AWS_EC2_METADATA_DISABLED = 'true'
.\.venv\Scripts\python.exe -m flask --app app run --host 127.0.0.1 --port 5000
```

1. Disconnect Wi-Fi and open [the local app](http://127.0.0.1:5000/). Use a fictional student account and a non-sensitive PDF you created.
2. Show the dashboard, drag a PDF onto the upload form and add a title, subject, branch, semester and description.
3. Search by title, filter by semester, download the result and open it. Explain that the counter measures download requests.
4. In a private browser window use a different demo account. Show that the student can download the PDF and has no management controls for another student's work.
5. As the owner, edit the title and delete only the disposable note. Explain how a pending cleanup record handles storage failures.
6. Use the [architecture diagram](../README.md#cloud-architecture) to explain the EC2 role, private bucket and five-minute signed downloads. Label this as a local demonstration.

Stop with Ctrl+C and close the demo terminal to discard the environment overrides. No AWS service must remain running for this demonstration. Review [cost management](cost-management.md) separately.

## Verification

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
```

If Windows Application Control blocks the SQLAlchemy compiled extension, use the supported pure Python build in a fresh virtual environment. Set `$env:DISABLE_SQLALCHEMY_CEXT = '1'` and install with `python -m pip install --no-binary SQLAlchemy -r requirements.txt` using that environment's interpreter. Keep system security settings enabled.
