# Deploy CloudNotes to an existing EC2 instance

For an existing installation that only needs S3, skip provisioning and use the [S3 update procedure](aws-s3-setup.md).

CloudNotes runs behind loopback-only Nginx and Gunicorn on the EC2 instance. Use an SSH tunnel to test from your laptop. This procedure uses an existing Ubuntu instance and its existing EBS volume.

## Verify SSH

In the EC2 console, select the instance in its region. Confirm it is running and note its current public IPv4 and public DNS. Under **Actions → Monitor and troubleshoot → Get system log**, find the ED25519 SSH host key fingerprint. Compare the SHA256 fingerprint presented by SSH against that value before accepting it. If SSH reports a changed key, verify the instance and host key again before updating any trust entry. Restrict TCP 22 to your source IP in the security group. [AWS SSH prerequisites](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/connection-prereqs-general.html)

From PowerShell in the CloudNotes folder, substitute the verified DNS name. Keep the PEM in your user profile with Windows ACLs restricted to its owner and system administrators.

```powershell
$ec2 = 'VERIFIED-PUBLIC-DNS'
$key = Join-Path $env:USERPROFILE 'Downloads/YOUR-KEY.pem'
ssh -o HostKeyAlgorithms=ssh-ed25519 -i $key "ubuntu@$ec2"
```

After accepting the verified fingerprint, use strict host checking for all subsequent operations.

## Package, transfer, and install

```powershell
$archive = python deploy/package.py
tar.exe -tzf $archive
scp -o StrictHostKeyChecking=yes -i $key $archive "ubuntu@${ec2}:cloudnotes-release.tar.gz"
ssh -o StrictHostKeyChecking=yes -i $key "ubuntu@$ec2" 'set -eu; stage=$(mktemp -d); tar -xzf "$HOME/cloudnotes-release.tar.gz" -C "$stage" deploy/deploy.sh; sudo bash "$stage/deploy/deploy.sh" "$HOME/cloudnotes-release.tar.gz"'
```

The package uses an explicit list of source files and templates. It excludes your Windows environment, credentials, SQLite data, and PDFs. The installer checks server disk and memory, updates Ubuntu packages, creates a dedicated service user, and installs dependencies into a release-specific virtual environment. It runs pytest with separate test data before switching releases. On first start, Flask creates the EC2 database. Subsequent deployments reuse the same database and PDF directory. Periodically prune old releases after confirming the current release works and keeping a rollback version.

| Item | Location |
| --- | --- |
| Active source | `/opt/cloudnotes/current` |
| Application database | `/var/lib/cloudnotes/cloudnotes.db` |
| Local PDFs on EC2 | `/var/lib/cloudnotes/uploads/` |
| Root-readable environment | `/etc/cloudnotes/cloudnotes.env` |
| Systemd unit | `/etc/systemd/system/cloudnotes.service` |
| Nginx site | `/etc/nginx/sites-available/cloudnotes` |

[Gunicorn and systemd configuration](../deploy/cloudnotes.service) uses the Flask factory `app:create_app()`, one worker, four threads, and a 120-second timeout. [Nginx configuration](../deploy/cloudnotes.nginx) allows a 21 MiB request body and proxies to Gunicorn on port 8000. The app permits 20 MiB per PDF. The tunnel-only configuration uses HTTP over SSH and leaves secure-cookie mode off. The systemd unit has debug mode off and starts at boot.

## Verify and access privately

Run on EC2:

```bash
systemctl is-active cloudnotes nginx
systemctl is-enabled cloudnotes nginx
sudo nginx -t
curl -fsS -o /dev/null http://127.0.0.1:8080/login
```

On a disposable installation only, run `python3 /opt/cloudnotes/current/deploy/smoke.py`. The smoke test creates two synthetic accounts and deletes its test note. Verify persistence by creating a disposable note, restarting `cloudnotes`, then signing in and downloading that note again. Check mobile width in your browser's responsive design mode and use a real PDF to verify it opens.

Run on Windows and leave the terminal open:

```powershell
ssh -N -o ExitOnForwardFailure=yes -o StrictHostKeyChecking=yes -i $key -L 127.0.0.1:8081:127.0.0.1:8080 "ubuntu@$ec2"
```

Open `http://127.0.0.1:8081` locally once deployment and the tunnel work. No inbound rule for 8080 is needed.

## Public HTTPS when approved

Use an appropriate DNS name or supported certificate arrangement. Create a separate Nginx HTTPS server for that name. Set `listen 443 ssl;`, the certificate and private key paths, and reuse the existing proxy location and 21 MiB body limit. Preserve `proxy_set_header X-Forwarded-Proto $scheme;` and `proxy_set_header Host $http_host;` so Flask receives the original scheme and host. Gunicorn stays loopback-only. Set `SESSION_COOKIE_SECURE=1` and `TRUST_PROXY_PROTO=1` in the server environment, validate Nginx with `sudo nginx -t`, and restart CloudNotes and reload Nginx. With secure cookies enabled, verify sign-in over the HTTPS hostname. The HTTP tunnel can still serve the landing page, but browsers may withhold the secure session cookie there.

For a public demo, obtain approval before allowing inbound TCP 443. Open 80 only if the certificate method needs it or for an HTTPS redirect. Keep SSH scoped to your IP and keep 8000/8080 closed publicly. Test HTTPS certificates, registration, sign-in, and PDF transfers before sharing a public URL. Add upload malware scanning and registration rate limiting before allowing general public sign-ups.

## Back up and restore

Run the [backup script](../deploy/backup.sh) on EC2 with sudo and a new destination path. It briefly stops CloudNotes to capture a consistent copy of SQLite and local PDFs, then restarts it. To download the root-owned archive, use sudo to make a copy in a private directory owned by your SSH account, transfer that copy with SCP, then remove the temporary server copies after validating the archive. It contains student data. Keep it private. Export S3 objects separately if S3 mode is enabled. Record the configuration choices without copying secrets into a project repository.

To restore, deploy the code to the target instance, stop `cloudnotes`, archive any existing `/var/lib/cloudnotes` data, and extract the verified backup to a staging directory. Put the restored directory in `/var/lib/cloudnotes`, set ownership to `cloudnotes:cloudnotes` recursively, verify the environment paths, and start the service. Verify sign-in and PDF downloads. Generate a new session secret on a replacement host. Students will sign in again.
