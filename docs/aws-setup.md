# Amazon S3 setup

## Create a private bucket

1. In the S3 console, create a general-purpose bucket with a globally unique name in the region you plan to use, for example `ap-south-1`.
2. Keep **Object Ownership** set to **Bucket owner enforced** and keep all four **Block Public Access** settings enabled. Use SSE-S3 default encryption for this setup.
3. Keep the same bucket and region configured for any existing S3 notes. The database stores the object key and provider. The bucket is configured per deployment.

A private bucket avoids direct anonymous reads. Flask can issue a presigned URL after it checks a student’s session. The link grants access to one object for five minutes, or less if the signing credentials expire. Treat it like a temporary password. [AWS Block Public Access](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html) · [AWS presigned URLs](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html)

## Give the app an IAM identity

Ask an AWS administrator to attach the following identity policy to the app's role or IAM Identity Center permission set. Replace `YOUR-BUCKET`. The policy grants object operations only under the CloudNotes prefix. The app uses one conditional PUT per PDF.

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
    "Resource": "arn:aws:s3:::YOUR-BUCKET/notes/*"
  }]
}
```

For optional workstation access only, install AWS CLI v2 for Windows. If your organization has IAM Identity Center, your administrator can give you the start URL and region for the profile:

```powershell
aws --version
aws configure sso --profile cloudnotes
aws sso login --profile cloudnotes
aws sts get-caller-identity --profile cloudnotes
```

Boto3 can also use other standard SDK credential sources. For EC2, attach an IAM role through an instance profile and omit `AWS_PROFILE`. Keep AWS credentials outside the project. [AWS CLI installation](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html) · [AWS CLI SSO configuration](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sso.html)

## Switch on S3 and test it

On EC2 use [the systemd environment](aws-s3-setup.md). For a separate workstation S3 test only, update `.env` with `STORAGE_PROVIDER=s3`, your `AWS_S3_BUCKET`, the matching `AWS_REGION`, and `AWS_PROFILE=cloudnotes` if using the profile above. Sign into the profile and restart Flask.

1. Upload a disposable PDF through CloudNotes. Check for a new object under `notes/` in the S3 console using an authorized identity.
2. Download while signed in. In the browser network panel, Flask should redirect to a signed S3 URL, and the PDF should download. A direct unsigned S3 object URL should be denied.
3. Check that earlier local notes still download. Delete the test upload and verify its active S3 object is gone. For versioned buckets, earlier versions can still exist.
4. If storage fails, inspect Flask logs for region, credential, bucket, or permission errors. Reauthenticate SSO if it expired.

## Move existing local PDFs to S3

Stop the website and back up `instance/` and `uploads/`. Configure the bucket, region, and profile as above, then run:

```powershell
.\.venv\Scripts\python.exe -m flask --app app migrate-local-to-s3
```

The command copies each PDF before switching its row to S3 and retains the local copy. If interrupted, fix the failure and rerun. Completed rows are skipped. If an upload succeeded before a failed database commit, the conditional write prevents overwriting that key. Reconcile the existing object with the source and database before retrying. Restart the site and verify migrated downloads before archiving local copies.

## Billing and cleanup

In **Billing and Cost Management → Budgets**, create a cost budget and add actual and forecast alerts with an email recipient. Confirm the subscription if prompted. An alert is a notification and does not stop spending. Check storage, requests, transfer, and retained versions. [AWS Budgets](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-managing-costs.html)

When retiring the project, back up the files and database, empty and delete the project bucket using an authorized identity, and remove dedicated IAM access. For a versioned bucket, empty versions and delete markers as well. If you deployed to EC2, terminate the instance and check for retained EBS volumes, snapshots, public IP addresses, and load balancers. [Deleting an S3 bucket](https://docs.aws.amazon.com/AmazonS3/latest/userguide/delete-bucket.html)
