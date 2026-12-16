# CloudNotes on EC2 and private S3

The example deployment in Mumbai runs Nginx on loopback port 8080 and Gunicorn on 8000 under cloudnotes.service. The [SSH tunnel](aws-deployment.md#verify-and-access-privately) uses strict host verification and exposes only http://127.0.0.1:8081/ on the laptop. SQLite lives at /var/lib/cloudnotes/cloudnotes.db on EBS. Check volume encryption in the EC2 console with an authorized identity. The application needs no EC2 volume management privileges.

## Update an existing installation

1. Verify the SSH fingerprint and instance ID. Keep a root-only copy of the existing environment, service configuration and code. Use SQLite's online backup API, run PRAGMA integrity_check on the copy and back up local PDFs separately. Keep student data and secrets outside Git.
2. Use an IAM role attached to the instance through an instance profile. Compare the effective permissions with the [restricted object policy](aws-setup.md) scoped to arn:aws:s3:::your-private-bucket/notes/*. The application needs s3:PutObject, s3:GetObject and s3:DeleteObject. HeadBucket separately uses s3:ListBucket on the bucket. The role supplies temporary credentials through Boto3. Check the role name with STS GetCallerIdentity. Never print credentials or signed requests.
3. Confirm the deployed version includes the S3 storage service and its dependencies. In `/etc/cloudnotes/cloudnotes.env`, replace the examples below with the bucket region and name, preserving existing secrets and data paths. Leave AWS_PROFILE and static keys unset.

```dotenv
STORAGE_PROVIDER=s3
AWS_REGION=ap-south-1
AWS_S3_BUCKET=your-private-bucket
```

4. Run `sudo systemctl restart cloudnotes`, check `systemctl is-active cloudnotes nginx` and load /login through the tunnel. If startup fails restore the previous module and environment and restart CloudNotes. Preserve the live database. Keep bucket settings available for rows already stored in S3.

## Verify a complete transfer

1. Sign in and drop a non-sensitive PDF on Upload notes. Flask checks the extension, signature and size (20 MiB maximum). The backend writes a UUID-based notes/<key>.pdf with SSE-S3 and [If-None-Match](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html). Keep Block Public Access enabled. Repeated filenames get independent keys.
2. Compare the S3 console key and size with `SELECT id, storage_provider, storage_key, file_size FROM notes;` in read-only SQLite. Prefix the stored filename with notes/ for S3. Older local rows still resolve under /var/lib/cloudnotes/uploads.
3. Download through the library and compare SHA-256 with Get-FileHash on both files. Flask checks login and signs a [five-minute link](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html) for the regional virtual host. A global endpoint redirect can invalidate the signature. Keep links out of screenshots and logs.
4. Check that an anonymous request redirects to login and unsigned S3 access fails. A second student must receive 403 for deletion. Delete only a disposable upload as its owner and verify the row disappears and HeadObject returns 404. See [cleanup retries](architecture.md) if deletion fails.

## Evidence for a private deployment review

- [ ] Signed-in library with a synthetic sample
- [ ] S3 object details showing the matching key, Standard storage and SSE-S3
- [ ] Matching file hashes and successful deletion of a separate test object

## After credits expire

Keep Windows .env set to STORAGE_PROVIDER=local. Before expiry, test [local mode](local-setup.md) offline with a separate sample and retain authorized backups outside AWS. Switching providers does not copy cloud data. See [cost management](cost-management.md) for retained storage and compute charges.
