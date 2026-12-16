# Architecture

Flask owns authentication, authorization, metadata, and routing. The browser submits HTML forms and renders Jinja pages. JavaScript enhances the upload form with drag-and-drop and reports browser-to-Flask transfer progress. When Flask is uploading to S3 or saving metadata, the status reads “Saving note”.

SQLite holds users and notes in separate tables. Each note belongs to one user. Storage keys are random UUID-based names, while the safe original filename is used in download headers. Each row records whether that PDF lives on disk or in S3. Changing the default provider only affects new uploads.

For a download request, Flask checks the session, prepares an attachment response or a redirect, and increments the counter with a SQL expression. The metric counts successful request handling, including URLs issued by Flask. It cannot confirm whether a browser completed an S3 transfer. The dashboard sums counts for notes still in the library.

SQLite and S3 do not share a transaction. Deletion commits the database change and a pending cleanup record together, then tries to remove the object. Retry cleanup with `flask --app app purge-deleted-files`. If an upload saves a file but the database commit fails, the app tries to queue and clean up the object. If the database remains unavailable, consult the application log to reconcile the object key. Back up SQLite and the PDF store together.

Passwords are hashed with Werkzeug. State-changing forms use CSRF tokens, and files are served as attachments after authentication. The extension and first five bytes establish only that a file looks like a PDF. They do not establish whether it is a well-formed or safe document. Before public deployment, add quarantine, malware scanning, and moderation.

## EC2 deployment topology

```mermaid
flowchart LR
    Browser[Windows browser on 8081] --> Tunnel[SSH tunnel]
    Tunnel --> Nginx[Nginx on EC2 loopback 8080]
    Nginx --> Gunicorn[Gunicorn on EC2 loopback 8000]
    Gunicorn --> Flask[CloudNotes Flask factory]
    Flask --> Database[(SQLite on EBS)]
    Flask -. older local notes .-> Disk[PDF directory on EBS]
    Flask --> S3[Private S3 in Mumbai]
    Browser -. authenticated presigned download .-> S3
```

Both EC2 listeners bind to loopback in the private test configuration. The EC2 IAM role supplies temporary credentials when S3 is enabled. Systemd supervises Gunicorn and starts it after reboot. The Windows installation has its own database, uploads directory, and environment.