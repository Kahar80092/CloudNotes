# Deployment guide

| Goal | Procedure |
| --- | --- |
| Run without AWS, including after credits expire | [Local installation and demo](local-setup.md) |
| Deploy on Ubuntu with Gunicorn and Nginx | [EC2 installation, tunnel, backup and restore](aws-deployment.md) |
| Configure the storage role | [S3 bucket and IAM policy](aws-setup.md) |
| Enable S3 on an existing host | [Service environment and transfer checks](aws-s3-setup.md) |
| Understand storage behavior | [Architecture and failure handling](architecture.md) |
| Plan for the end of credits | [Cost management](cost-management.md) |

The included systemd unit runs Gunicorn. The Windows Flask development server is for loopback demonstrations. When updating an existing installation, preserve its data paths and secrets. Rehearse backup and restore with a disposable copy before a migration.

## Optional Windows WSGI server

Waitress is included for a local demonstration without the Flask development server. From the repository root, use the same environment variables as the local guide and run the following in PowerShell.

```powershell
.\.venv\Scripts\waitress-serve.exe --listen=127.0.0.1:5000 --call app:create_app
```

Use one server at a time on that port. For an internet-facing deployment, review HTTPS, registration controls and upload safety before allowing public traffic.
