# Can a report writer access private notes?

This offline design review considers a proposed export of redacted ArguMate reports to S3. The current lab uses local storage. No AWS account was inspected, no resources were deployed and no credentials are required.

## Scope

The export worker needs to write a report to a known object key. It has no reason to read notes, enumerate the bucket, delete objects or change access policies. The [fixture and checks](check_export_policy.py) compare two synthetic configurations for that worker.

| Review item | Initial fixture | Revised fixture |
| --- | --- | --- |
| IAM action | All S3 actions | Only `s3:PutObject` |
| IAM resource | Any resource | `arn:aws:s3:::example-argumate-reports/redacted/*` |
| Bucket public access blocks | Four flags disabled | All four enabled |

## Reproduction

Run `python3 docs/check_export_policy.py` from the project root. Codex ran this check locally. It reported three findings on the initial fixture and zero on the revised one. It also rejected seven individual regressions covering a different action, unrestricted resources, an extra statement and removal of each of the four flags.

## Decision and limitations

Use a dedicated workload role with temporary credentials. Keep raw notes out of the export path and verify redaction before writing. A prefix alone cannot enforce redaction. PutObject can overwrite an existing key, so use unique keys and review retention requirements.

This checker compares a narrowly specified document shape. It cannot calculate effective permissions. Disabled bucket flags alone do not establish public exposure. Before deployment, review other applicable policies and account-level controls, then verify allowed and denied operations in an isolated account.

AWS references • [IAM best practices](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html) · [S3 permissions](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-policy-language-overview.html) · [Block Public Access](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html)
